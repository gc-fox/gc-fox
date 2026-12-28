"""
Authenticated web session for geocaching.com.

Uses the GC account credentials stored in gc-fox's keyring (via keyring_util)
to create a requests.Session that can access authenticated pages like the
Pocket Query management page.

The session is a process-level singleton. The website ends a login after a
while, and several pages then look merely empty instead of failing, so
get_session() checks the login every few minutes and renews it when needed.
Call reset_session() to force re-login on the next use.

Relocated from ``gcprivate/gc_web_session.py`` (2026-08-13): unlike the official
partner-API client, this only ever needs the user's own GC username/password, so
it ships in the public build. See ``docs/reference/geocaching-com-web.md``.
"""

import logging
import threading
import time
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from django.utils.translation import gettext
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from accounts import keyring_util
from accounts.user_agent import USER_AGENT

logger = logging.getLogger(__name__)

_GC_LOGIN_URL = "https://www.geocaching.com/account/signin"
# Answers with a token only when logged in, so it shows whether the session is valid
# (same source c:geo uses). Returns {token_type, access_token, expires_in}.
_GC_API_TOKEN_URL = "https://www.geocaching.com/account/oauth/token"

# How long a login is trusted before get_session() checks it again (seconds).
_CHECK_INTERVAL = 300.0

_session: requests.Session | None = None
_checked_at = 0.0
_session_lock = threading.Lock()


def _get_gc_credentials() -> tuple[str, str]:
    """Return (username, password) from gc-fox's keyring."""
    from accounts.models import UserAccount

    acct = UserAccount.objects.filter(platform="gc").first()
    if not acct:
        raise RuntimeError("No GC account configured — add one in Settings > Accounts.")

    password = keyring_util.get_password("gc", acct.username)
    if not password:
        raise RuntimeError(
            f"No password stored for GC account '{acct.username}'. "
            "Go to Settings > Accounts and re-enter the password."
        )
    return acct.username, password


class RateLimited(requests.HTTPError):
    """geocaching.com answered 429 (too many requests) for this page."""


# A refused page stays refused for many minutes and the answer does not say how long,
# so it is left alone for this time instead of being tried again and again (seconds).
_BLOCK_TIME = 600.0
# Requests are spread out to keep the load on the site small: a few may follow each
# other directly, as when a person opens a page, after that one per interval (seconds).
# The classic trackable pages have the tightest limit and never get such a burst.
_INTERVAL = 2.5
_BURST = 5
_limit_lock = threading.Lock()
_blocked: dict[str, float] = {}
_next = 0.0
_track_next = 0.0


def _pace(path: str) -> None:
    global _next, _track_next
    with _limit_lock:
        now = time.monotonic()
        wait = max(0.0, _next - now - (_BURST - 1) * _INTERVAL)
        _next = max(_next, now) + _INTERVAL
        if path.startswith("/track/"):
            wait = max(wait, _track_next - now)
            _track_next = now + wait + _INTERVAL
    if wait > 0:
        time.sleep(wait)


class _WebsiteAdapter(HTTPAdapter):
    """Spreads out the requests and leaves pages alone that the site is refusing."""

    def send(self, request, **kwargs):
        path = urlsplit(request.url).path
        if time.monotonic() >= _blocked.get(path, 0.0):
            _pace(path)
            resp = super().send(request, **kwargs)
            if resp.status_code != 429:
                return resp
            resp.close()
            _blocked[path] = time.monotonic() + _BLOCK_TIME
            logger.warning("geocaching.com answered 429 for %s, not using it for %d minutes",
                           path, _BLOCK_TIME // 60)
        raise RateLimited(
            "geocaching.com is limiting requests right now. Please try again in a few minutes.")


CONSENT_KEY = "gc_website_allowed"


class ConsentMissing(RuntimeError):
    """The user has not allowed gc-fox to use their account on the website."""


def website_allowed() -> bool:
    from preferences.models import UserPreference
    return bool(UserPreference.get(CONSENT_KEY, False))


def _require_consent() -> None:
    if not website_allowed():
        raise ConsentMissing(gettext(
            "This needs access to the geocaching.com website. Please read the note under "
            "Settings > Accounts and allow it there first."
        ))


class LoginRejected(RuntimeError):
    """geocaching.com did not accept the username or password."""


def _login() -> requests.Session:
    """Create a new requests.Session logged in with the stored credentials."""
    return _login_as(*_get_gc_credentials())


def _login_as(username: str, password: str) -> requests.Session:
    _require_consent()
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    # The server drops idle connections; repeating a GET is safe, a POST is not.
    session.mount("https://", _WebsiteAdapter(max_retries=Retry(
        total=2, connect=2, read=1, status=0, backoff_factor=0.5, allowed_methods={"GET"},
        respect_retry_after_header=False,
    )))

    r = session.get(_GC_LOGIN_URL, timeout=15)
    r.raise_for_status()

    soup = BeautifulSoup(r.text, "html.parser")
    csrf_input = soup.find("input", {"name": "__RequestVerificationToken"})
    if not csrf_input:
        raise RuntimeError("Login page did not contain a CSRF token — site may have changed.")

    r = session.post(
        _GC_LOGIN_URL,
        data={
            "__RequestVerificationToken": csrf_input["value"],
            "ReturnUrl": "/play",
            "UsernameOrEmail": username,
            "Password": password,
        },
        timeout=15,
        allow_redirects=True,
    )
    r.raise_for_status()

    if "account/signin" in r.url:
        raise LoginRejected(
            "Website login failed — check your GC credentials in Settings > Accounts."
        )

    logger.info("Logged in to geocaching.com as %s", username)
    return session


def test_credentials(username: str, password: str) -> tuple[bool, str]:
    """Try a separate login, leaving the shared session alone."""
    try:
        _login_as(username, password).close()
    except LoginRejected:
        return False, "Invalid credentials"
    except ConsentMissing as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001
        return False, f"Login request failed: {exc}"
    return True, "Credentials valid"


def _is_logged_in(session: requests.Session) -> bool:
    try:
        resp = session.get(_GC_API_TOKEN_URL, headers={"Accept": "application/json"}, timeout=15)
    except RateLimited:
        return True  # says nothing about the login; logging in again would only add requests
    except requests.RequestException:
        return False
    return resp.ok and "account/signin" not in resp.url


def get_session() -> requests.Session:
    """Return the authenticated session singleton, logging in if needed."""
    global _session, _checked_at
    with _session_lock:
        if _session is not None and time.monotonic() - _checked_at > _CHECK_INTERVAL:
            if _is_logged_in(_session):
                _checked_at = time.monotonic()
            else:
                logger.info("geocaching.com web session is no longer valid, logging in again")
                _session = None
        if _session is None:
            _session = _login()
            _checked_at = time.monotonic()
        return _session


def reset_session() -> None:
    """Force a fresh login on the next call."""
    global _session
    with _session_lock:
        _session = None

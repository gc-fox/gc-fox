"""The logged-in user's own profile, read from the website."""
import json

from bs4 import BeautifulSoup

from geocaches.sync.gc_web.session import get_session, reset_session

# Any page of the /live and /plan apps embeds the user; this one needs no cache code.
_PAGE_URL = "https://www.geocaching.com/plan/lists"


def get_my_profile_web(*, session=None) -> dict:
    """Same keys as the partner API client's ``get_my_profile()``, plus ``public_guid``."""
    session = session or get_session()
    resp = session.get(_PAGE_URL, timeout=30)
    resp.raise_for_status()
    if "account/signin" in resp.url:
        reset_session()
        raise RuntimeError("Web session expired while loading your profile")
    script = BeautifulSoup(resp.text, "html.parser").find("script", id="__NEXT_DATA__")
    props = json.loads(script.string).get("props", {}).get("pageProps", {}) if script and script.string else {}
    user = props.get("gcUser")
    if not user:
        raise RuntimeError("Could not find your profile on geocaching.com — site may have changed.")
    home = user.get("homeCoordinate") or {}
    return {
        "username": user.get("username") or "",
        "reference_code": user.get("referenceCode") or "",
        "public_guid": user.get("publicGuid") or "",
        "membership_level": user.get("membershipLevel") or 0,
        "find_count": user.get("findCount"),
        "hide_count": user.get("hideCount"),
        "favorite_points": None,
        "avatar_url": ((user.get("image") or {}).get("imageUrl") or "").replace("{0}/", ""),
        "joined_date": (user.get("dateCreated") or "")[:10],
        "home_lat": home.get("latitude"),
        "home_lon": home.get("longitude"),
    }

"""Asks GitHub whether a newer gc-fox release exists.

Only release builds ask, on start and then once a day while running. The request
carries nothing but the gc-fox version. GitHub's "latest" leaves out drafts and
pre-releases.
"""
import logging
import platform
import re
import threading
import time

import requests
from django.conf import settings

from preferences.models import UserPreference

logger = logging.getLogger(__name__)

REPO_URL = "https://github.com/gc-fox/gc-fox"
_LATEST_URL = "https://api.github.com/repos/gc-fox/gc-fox/releases/latest"
_INTERVAL = 24 * 3600.0
_TAG_RE = re.compile(r"v(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?")
_ARCHIVES = {"Windows": ("windows", "zip"), "Darwin": ("macos", "zip"), "Linux": ("linux", "tar.gz")}

_lock = threading.Lock()
_next_check = float("-inf")
_latest = ""


def _version_key(tag: str) -> tuple | None:
    m = _TAG_RE.fullmatch(tag)
    if not m:
        return None
    major, minor, patch, rc = m.groups()
    return int(major), int(minor), int(patch), int(rc) if rc else float("inf")


def is_newer(tag: str, current: str) -> bool:
    new, old = _version_key(tag), _version_key(current)
    return bool(new and old and new > old)


def check_now() -> None:
    global _latest
    try:
        resp = requests.get(_LATEST_URL, timeout=10, headers={
            "User-Agent": f"gc-fox/{settings.APP_VERSION}", "Accept": "application/vnd.github+json"})
        resp.raise_for_status()
        tag = resp.json().get("tag_name") or ""
    except (requests.RequestException, ValueError) as exc:
        logger.info("Update check failed: %s", exc)  # often just offline
        return
    if _version_key(tag):
        _latest = tag


def available_update() -> dict | None:
    """The newer release, if one is known. Starts the check in the background when due."""
    global _next_check
    if not _version_key(settings.APP_VERSION) or not UserPreference.get("update_check", True):
        return None
    if not settings.TASKS_RUN_SYNC:
        with _lock:
            due = time.monotonic() >= _next_check
            if due:
                _next_check = time.monotonic() + _INTERVAL
        if due:
            threading.Thread(target=check_now, name="update-check", daemon=True).start()
    if not is_newer(_latest, settings.APP_VERSION):
        return None
    update = {"version": _latest, "notes_url": f"{REPO_URL}/releases/tag/{_latest}"}
    if platform.system() in _ARCHIVES:
        name, ext = _ARCHIVES[platform.system()]
        variant = "-debug" if settings.DEBUG else ""
        update["download_url"] = f"{REPO_URL}/releases/download/{_latest}/gc-fox-{name}{variant}.{ext}"
    return update

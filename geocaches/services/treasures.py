"""
Digital Treasures service — read-only scrape of geocaching.com's Treasures.

There is no partner API for Treasures (see ``docs/reference/geocaching-com.md``
§5), so this uses the authenticated web session (like Pocket Queries).  Each
collection's earning criteria (cache types / sizes / favourite points) is parsed
into a filter so gc-fox can list candidate caches from the local DB — the
equivalent of gc.com's "Treasure map".

Brittle by nature: it parses gc.com markup + undocumented endpoints, and most
collections are premium-gated.
"""

from __future__ import annotations

import json
import logging
from datetime import date
from urllib.parse import parse_qs, urlparse

from django.utils.translation import gettext as _

logger = logging.getLogger(__name__)

_BASE = "https://www.geocaching.com/play/treasure"


# ---------------------------------------------------------------------------
# HTML / criteria parsing
# ---------------------------------------------------------------------------

def _soup(html: str):
    from bs4 import BeautifulSoup
    return BeautifulSoup(html or "", "html.parser")


def _access_token(page_html: str) -> str:
    el = _soup(page_html).select_one("#digital-treasure-config")
    try:
        return json.loads(el.string).get("accessToken") or "" if el else ""
    except (TypeError, ValueError):
        return ""


def _open_page():
    """Load the treasure page → ``(session, access token)``.

    The web session lives as long as the server, so it may have expired or its
    connection may have been dropped: log in again once before giving up.
    """
    import requests

    from geocaches.sync.gc_web.session import get_session, reset_session

    for attempt in (1, 2):
        try:
            session = get_session()
            resp = session.get(_BASE, timeout=30)
            resp.raise_for_status()
            token = _access_token(resp.text)
            if token:
                return session, token
            logger.warning("No treasure access token on %s", resp.url)
        except requests.RequestException as exc:
            logger.warning("Treasure page failed to load: %s", exc)
            if attempt == 2:
                raise
        reset_session()
    raise RuntimeError(_("geocaching.com did not return your Treasures. Please try again later."))


def _to_int(v) -> int:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return 0


def _parse_date(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def _parse_collection_el(el) -> dict | None:
    """Parse one collection element (active accordion or grid card) → dict."""
    def attr(*names):
        for n in names:
            v = el.get(n)
            if v:
                return v
        return ""

    cid = attr("data-collection-id", "data-id")
    title = attr("data-title")
    if not (cid and str(cid).isdigit() and title):
        return None
    found, total = _to_int(attr("data-found")), _to_int(attr("data-total"))
    # Grid cards carry a clean data-iscompleted; the accordion's
    # data-collection-iscompleted is a server-template artefact, so only trust
    # an explicit "true" (+ found>=total fallback).
    is_completed = str(attr("data-iscompleted")).lower() == "true"
    if total and found >= total:
        is_completed = True
    return {
        "collection_id": int(cid),
        "name": title.strip(),
        "description": attr("data-description").strip(),
        "image_url": attr("data-image"),
        "found": found,
        "total": total,
        "is_completed": is_completed,
        "premium_only": str(attr("data-premiumonly")).lower() == "true",
        "start_date": _parse_date(attr("data-startdate")),
        "criteria_url": attr("data-treasuremapurl"),  # only on the accordion
    }


def parse_criteria_url(url: str) -> dict:
    """gc.com search/map URL → criteria dict.

    Reads ``ct`` (cache-type ids), ``cs`` (size ids) and ``fp`` (min favourite
    points), mapping ids to gc-fox values via the GC client tables.
    """
    from geocaches.sync.gc_reference import _SIZE_MAP, _TYPE_MAP
    q = parse_qs(urlparse(url or "").query)

    def ids(key):
        raw = (q.get(key, [""])[0] or "")
        return [int(x) for x in raw.split(",") if x.strip().isdigit()]

    type_ids, size_ids = ids("ct"), ids("cs")
    return {
        "type_ids": type_ids,
        "types": [_TYPE_MAP[i] for i in type_ids if i in _TYPE_MAP],
        "size_ids": size_ids,
        "sizes": [_SIZE_MAP[i] for i in size_ids if i in _SIZE_MAP],
        "min_fp": _to_int(q.get("fp", ["0"])[0]),
    }


def criteria_to_where_sql(criteria: dict) -> str:
    """Build a list-view ``where_sql`` selecting unfound candidate caches."""
    def lit(s):
        return "'" + str(s).replace("'", "''") + "'"

    parts = []
    if criteria.get("types"):
        parts.append("cache_type IN (" + ", ".join(lit(t) for t in criteria["types"]) + ")")
    if criteria.get("sizes"):
        parts.append("size IN (" + ", ".join(lit(s) for s in criteria["sizes"]) + ")")
    if criteria.get("min_fp"):
        parts.append(f"fav_points >= {int(criteria['min_fp'])}")
    if not parts:
        return "1 = 0"
    parts += ["found = 0", "completed = 0", "status = 'Active'"]
    return " AND ".join(parts)


# ---------------------------------------------------------------------------
# Refresh (scrape + upsert)
# ---------------------------------------------------------------------------

def _fetch_criteria_url(session, hdr, cid: int) -> str:
    try:
        r = session.get(
            _BASE + "/collections/GetPlayerTreasureCollectionJson",
            params={"collectionId": cid, "hideLayout": "false"},
            headers=hdr, timeout=30,
        )
        j = r.json()
        return j.get("geocacheSearchUrl") or j.get("treasureMapUrl") or ""
    except Exception as exc:  # noqa: BLE001
        logger.warning("treasure criteria fetch failed for %s: %s", cid, exc)
        return ""


def fetch_collections() -> dict[int, dict]:
    """Scrape all collections + criteria, keyed by collection id.

    Raises on any failed or empty list request.
    """
    session, token = _open_page()
    hdr = {"AccessToken": token, "X-Requested-With": "XMLHttpRequest"}

    def post(path, data=None):
        resp = session.post(_BASE + path, data=data, headers=hdr, timeout=30)
        resp.raise_for_status()
        return resp

    collections: dict[int, dict] = {}

    def merge(c):
        if not c:
            return
        cur = collections.get(c["collection_id"])
        if cur is None:
            collections[c["collection_id"]] = c
        else:
            for k, v in c.items():
                if v not in (None, "", [], 0) or k not in cur or cur[k] in (None, ""):
                    cur[k] = v

    # 1. Active / priority collections (JSON accordionHtml; carry treasuremapurl)
    j = post("/GetActiveCollections").json()
    for el in _soup(j.get("accordionHtml", "")).select("[data-collection-id]"):
        merge(_parse_collection_el(el))

    # 2. Available + completed grids (paged)
    for completed in ("false", "true"):
        page_no = 1
        while page_no <= 50:
            html = post("/GetFilteredCollections", {
                "sort": "StartDate", "asc": "false",
                "showCompletedOnly": completed, "pageNumber": str(page_no),
            }).text
            els = _soup(html).select("[data-id][data-title]")
            before = len(collections)
            for el in els:
                merge(_parse_collection_el(el))
            if not els or len(collections) == before:
                break
            page_no += 1

    if not collections:
        raise RuntimeError(_("geocaching.com did not return your Treasures. Please try again later."))

    # 3. Criteria for incomplete collections only (completed need no candidates)
    for c in collections.values():
        if c.get("is_completed"):
            continue
        url = c.get("criteria_url") or _fetch_criteria_url(session, hdr, c["collection_id"])
        if url:
            c["criteria_url"] = url
            c["criteria"] = parse_criteria_url(url)

    return collections


def refresh() -> dict:
    """Fetch all collections and upsert them.  Returns a summary.

    The fetch raises before the database is touched, so an incomplete answer
    never removes stored collections.
    """
    from django.db import transaction

    from geocaches.models import TreasureCollection

    collections = fetch_collections()
    with transaction.atomic():
        for c in collections.values():
            TreasureCollection.objects.update_or_create(
                collection_id=c["collection_id"],
                defaults={
                    "name": c["name"],
                    "description": c.get("description", ""),
                    "image_url": c.get("image_url", ""),
                    "found": c.get("found", 0),
                    "total": c.get("total", 0),
                    "is_completed": c.get("is_completed", False),
                    "premium_only": c.get("premium_only", False),
                    "start_date": c.get("start_date"),
                    "criteria": c.get("criteria", {}),
                    "criteria_url": c.get("criteria_url", ""),
                },
            )
        TreasureCollection.objects.exclude(collection_id__in=collections).delete()
    return {"total": len(collections)}


# ---------------------------------------------------------------------------
# Read helpers for the dashboard tab
# ---------------------------------------------------------------------------

def list_collections():
    from geocaches.models import TreasureCollection
    return TreasureCollection.objects.all()


# Cache the scraped AccessToken so opening a detail modal doesn't re-fetch the
# whole treasure page every time. Cleared + retried if a call comes back bad.
_token_cache = None


def _session_and_token():
    from geocaches.sync.gc_web.session import get_session
    global _token_cache
    if not _token_cache:
        session, _token_cache = _open_page()
        return session, _token_cache
    return get_session(), _token_cache


def _fetch_treasure_type(session, token, tid) -> dict:
    """Per-treasure-type artwork (works for *locked* items — gc.com hides it in
    the collection view but exposes it here).  Returns ``{name, image_url}``."""
    try:
        r = session.get(
            _BASE + "/GetTreasureTypeDetails",
            params={"treasureTypeId": tid, "hideLayout": "false", "ownershipView": "false"},
            headers={"AccessToken": token, "X-Requested-With": "XMLHttpRequest"},
            timeout=20,
        )
        img = _soup(r.text).select_one("img[src*='gs-geo-images']")
        if img is None:
            return {}
        return {"name": (img.get("alt") or "").strip(), "image_url": img.get("src") or ""}
    except Exception:  # noqa: BLE001
        return {}


def fetch_detail(collection_id: int, reveal_locked: bool = False) -> dict:
    """Live-fetch one collection's detail (criteria text + treasure artwork).

    Returns ``{rules_desc, criteria, items: [{tid, locked, name, image_url}],
    has_locked}``.  Owned items carry their artwork; locked ones have no image
    unless *reveal_locked* is set, when their artwork is fetched in parallel
    from the per-treasure-type endpoint.
    """
    global _token_cache
    session, token = _session_and_token()

    def _call(tok):
        return session.get(
            _BASE + "/collections/GetPlayerTreasureCollectionJson",
            params={"collectionId": collection_id, "hideLayout": "false"},
            headers={"AccessToken": tok, "X-Requested-With": "XMLHttpRequest"},
            timeout=30,
        )

    try:
        j = _call(token).json()
    except Exception:  # noqa: BLE001 — stale token? refetch once
        _token_cache = None
        session, token = _session_and_token()
        j = _call(token).json()

    soup = _soup(j.get("html", ""))
    rules = soup.select_one("#how-to-find-rules-description")
    items = []
    for el in soup.select("[data-treasure-type-id]"):
        img = el.select_one("img")
        items.append({
            "tid": el.get("data-treasure-type-id"),
            "locked": str(el.get("data-locked", "")).lower() == "true",
            "name": (img.get("alt") if img else "") or "",
            "image_url": (img.get("src") if img else "") or "",
        })

    if reveal_locked:
        from concurrent.futures import ThreadPoolExecutor
        locked = [it for it in items if it["locked"] and it["tid"]]
        if locked:
            with ThreadPoolExecutor(max_workers=8) as ex:
                arts = list(ex.map(
                    lambda it: _fetch_treasure_type(session, token, it["tid"]), locked))
            for it, art in zip(locked, arts, strict=False):
                if art.get("image_url"):
                    it["image_url"] = art["image_url"]
                    it["name"] = art.get("name") or it["name"]

    return {
        "rules_desc": rules.get_text(" ", strip=True) if rules else "",
        "criteria": [" ".join(li.get_text(" ", strip=True).split())
                     for li in soup.select("li.prerequisite")],
        "items": items,
        "has_locked": any(it["locked"] for it in items),
    }


def dashboard_context() -> dict:
    from django.db.models import Count, Q, Sum

    from accounts.models import UserAccount
    from geocaches.models import TreasureCollection
    agg = TreasureCollection.objects.aggregate(
        collected=Sum("found"),
        completed=Count("id", filter=Q(is_completed=True)),
        n=Count("id"),
    )
    return {
        "treasure_total": agg["n"] or 0,
        "treasure_collected": agg["collected"] or 0,
        "treasure_completed": agg["completed"] or 0,
        "treasure_web_available": UserAccount.objects.filter(platform="gc").exists(),
    }

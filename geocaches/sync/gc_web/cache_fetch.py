"""
Web/tRPC-based full-mode geocache fetch — the no-partner-API-token
fallback for pulling complete cache detail (used where ``GCClient.get_caches()``
would otherwise be the only option).

**Live-verified 2026-08-13** via two HAR captures: the full bookmark-list
lifecycle (``web.lists.create``/``addGeocache``/``bulkAddGeocaches``/``delete``,
all under tRPC) and a list GPX download
(``POST /api/live/v1/gpx/list/{list_ref}``, plain REST, not tRPC — same
family as ``log_client.upload_log_image()``'s image endpoints). A single
CSRF token, fetched once from ``/plan/lists``, covers a whole batch —
confirmed identical (same token) across create/addGeocache/
bulkAddGeocaches/delete within one session, so ``fetch_caches_gpx()`` below
fetches it only once rather than per call.

The downloaded GPX is the **same standard Groundspeak 1.0.1 format** GC's
own Pocket Query system produces — confirmed to include
``long_description``, ``encoded_hints``, ``attributes``, difficulty/terrain,
container, and full ``logs`` (id/date/type/finder/text) for a real cache
checked in the capture. That means no new normalizer is needed at all:
``fetch_and_import_caches()`` hands the bytes straight to the existing
``geocaches.services.import_and_enrich("gpx", ...)`` pipeline, exactly as if
the GPX had been uploaded by the user.

**Batch size — confirmed live 2026-08-13.** ``bulkAddGeocaches`` hard-rejects
above 500: the tRPC server's own Zod validation returned ``"Array must
contain at most 500 element(s)"`` when 1000 real codes were tried in one
call (a precise, authoritative limit, not an inferred one). 500 succeeded
cleanly (500/500, 0 failures), and the resulting 500-cache GPX download also
succeeded (4.5MB, 1093 ``<wpt>`` elements — more than 500 because each cache
can carry companion waypoints too). A list's own total membership cap is
1000, per the fill counter (``x/1000``) shown on the list page's own UI.
``fetch_caches_gpx()`` enforces both: it chunks ``bulkAddGeocaches`` calls at
``BULK_ADD_MAX`` (500) and raises ``ValueError`` above ``LIST_MAX`` (1000)
rather than silently truncating or sending a call the server is known to
reject.
"""

import logging
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from django.utils.translation import gettext

from geocaches.sync.base import SyncResult
from geocaches.sync.gc_web import trpc
from geocaches.sync.gc_web.session import get_session
from geocaches.sync.rate_limiter import QuotaTracker, polite_delay

logger = logging.getLogger(__name__)

_LISTS_PAGE_URL = "https://www.geocaching.com/plan/lists"
_GPX_DOWNLOAD_URL = "https://www.geocaching.com/api/live/v1/gpx/list/{list_ref}"

# Confirmed live 2026-08-13 — see module docstring.
BULK_ADD_MAX = 500
LIST_MAX = 1000


def _left_today() -> int:
    return QuotaTracker.remaining("gc", "website")


def _limit_message(count: int) -> str:
    return gettext(
        "%(n)d cache(s) not fetched: gc-fox gets at most %(limit)d caches a day from the "
        "geocaching.com website. Use a Pocket Query for more."
    ) % {"n": count, "limit": QuotaTracker.WEBSITE_LIMIT}


def create_list(name: str, *, csrf_token: str, session: requests.Session) -> dict:
    """Create a new bookmark list. Returns the list object, incl. ``referenceCode``."""
    input_data = {"name": name, "type": {"code": "bm"}}
    try:
        return trpc.mutate(session, "web.lists.create", input_data, csrf_token=csrf_token)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in (401, 403):
            raise RuntimeError(gettext(
                "geocaching.com only offers this to Premium members, so gc-fox cannot fetch "
                "cache details with this account."
            )) from exc
        raise


def add_geocache(list_ref: str, gc_code: str, *, csrf_token: str, session: requests.Session) -> dict:
    """Add a single cache to a list. Returns a cache summary dict."""
    input_data = {"listReferenceCode": list_ref, "gcCode": gc_code}
    return trpc.mutate(session, "web.lists.addGeocache", input_data, csrf_token=csrf_token)


def bulk_add_geocaches(
    list_ref: str, gc_codes: list[str], *, csrf_token: str, session: requests.Session,
) -> dict:
    """Add multiple caches to a list in one call.

    Returns ``{"findCount": int, "successes": [{"referenceCode"}], "failures": [...]}``.

    Raises ``ValueError`` above ``BULK_ADD_MAX`` (500) — the server rejects
    a larger single call outright (confirmed live, see module docstring);
    callers with more codes should chunk (``fetch_caches_gpx()`` does this
    automatically).
    """
    if len(gc_codes) > BULK_ADD_MAX:
        raise ValueError(
            f"bulkAddGeocaches accepts at most {BULK_ADD_MAX} codes per call "
            f"(got {len(gc_codes)}) — the server rejects more with a 400. Chunk the request."
        )
    input_data = {"listReferenceCode": list_ref, "referenceCodes": gc_codes}
    return trpc.mutate(session, "web.lists.bulkAddGeocaches", input_data, csrf_token=csrf_token)


def delete_list(list_ref: str, *, csrf_token: str, session: requests.Session) -> bool:
    """Delete a list — and everything in it — in one call. Returns ``True`` on success."""
    input_data = {"referenceCode": list_ref}
    return trpc.mutate(session, "web.lists.delete", input_data, csrf_token=csrf_token)


def download_list_gpx(list_ref: str, *, csrf_token: str, session: requests.Session) -> bytes:
    """Download a list's contents as a standard Groundspeak GPX file (raw bytes)."""
    polite_delay()
    resp = session.post(
        _GPX_DOWNLOAD_URL.format(list_ref=list_ref),
        headers={trpc.CSRF_HEADER: csrf_token, "Accept": "application/gpx+xml"},
        timeout=120,
    )
    if resp.status_code == 403:
        raise RuntimeError(gettext(
            "geocaching.com refused the download. Downloading cache lists may need a Premium membership."
        ))
    resp.raise_for_status()
    return resp.content


def fetch_caches_gpx(gc_codes: list[str], *, session: requests.Session | None = None) -> bytes:
    """Fetch full cache detail for ``gc_codes`` as a GPX blob, via a scratch list.

    Creates a temporary bookmark list, bulk-adds the codes (chunked at
    ``BULK_ADD_MAX`` per call if needed), downloads the list as GPX, then
    deletes the list — self-contained, nothing left behind even if
    interrupted partway (cleanup runs in a ``finally``). Any codes that
    failed to add are logged, not raised — the caller gets whatever GPX the
    endpoint returns for the codes that did succeed.

    Raises ``ValueError`` above ``LIST_MAX`` (1000) — a single list can't
    hold more (see module docstring); split into multiple calls instead of
    silently truncating.

    Returns raw GPX bytes — feed to ``fetch_and_import_caches()`` below, or
    handle directly via ``geocaches.importers.import_gc_gpx``.
    """
    if len(gc_codes) > LIST_MAX:
        raise ValueError(
            f"fetch_caches_gpx() supports at most {LIST_MAX} codes per call "
            f"(a list can't hold more, got {len(gc_codes)}) — split into multiple calls."
        )

    if len(gc_codes) > _left_today():
        raise RuntimeError(_limit_message(len(gc_codes)))

    session = session or get_session()
    csrf_token = trpc.fetch_csrf_token(session, _LISTS_PAGE_URL)

    list_obj = create_list("gc-fox sync", csrf_token=csrf_token, session=session)
    list_ref = list_obj["referenceCode"]
    QuotaTracker.consume("gc", "website", len(gc_codes))
    logger.info("Web cache fetch: created scratch list %s for %d code(s)", list_ref, len(gc_codes))

    try:
        all_failures = []
        for i in range(0, len(gc_codes), BULK_ADD_MAX):
            chunk = gc_codes[i:i + BULK_ADD_MAX]
            add_result = bulk_add_geocaches(list_ref, chunk, csrf_token=csrf_token, session=session)
            all_failures.extend(add_result.get("failures") or [])
        if all_failures:
            logger.warning(
                "Web cache fetch: %d code(s) failed to add to scratch list %s: %s",
                len(all_failures), list_ref, all_failures,
            )
        if gc_codes and len(all_failures) >= len(gc_codes):
            raise RuntimeError(gettext("geocaching.com does not know %(codes)s.") % {
                "codes": ", ".join(gc_codes[:5]) + ("…" if len(gc_codes) > 5 else ""),
            })
        return download_list_gpx(list_ref, csrf_token=csrf_token, session=session)
    finally:
        try:
            delete_list(list_ref, csrf_token=csrf_token, session=session)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Web cache fetch: failed to clean up scratch list %s: %s", list_ref, exc)


def fetch_and_import_caches(
    gc_codes: list[str], *, tag_names: list[str] | None = None, session: requests.Session | None = None,
):
    """Fetch ``gc_codes`` via the web and import them through the normal GPX pipeline.

    Writes the fetched GPX to a temp file and delegates to
    ``geocaches.services.import_and_enrich("gpx", ...)`` — same code path as
    a user-uploaded GPX, including auto-enrichment. Returns the resulting
    ``ImportStats``.
    """
    from geocaches.services import import_and_enrich

    gpx_bytes = fetch_caches_gpx(gc_codes, session=session)

    with tempfile.NamedTemporaryFile(suffix=".gpx", delete=False) as tmp:
        tmp.write(gpx_bytes)
        tmp_path = tmp.name

    try:
        return import_and_enrich("gpx", tmp_path, tag_names=tag_names)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def fetch_and_import_all(codes: list[str], *, tag_names=None, cancel_event=None, task_info=None) -> SyncResult:
    """``fetch_and_import_caches()`` for any number of codes, one scratch list at a time.

    A failing list is recorded in the result and the next one still runs.
    Codes beyond the daily limit are left out and reported as an error.
    ``task_info.completed`` grows by the number of codes handled; its ``total``
    belongs to the caller.
    """
    result = SyncResult()
    left = _left_today()
    codes, postponed = codes[:left], codes[left:]
    if postponed:
        result.failed += len(postponed)
        result.errors.append(_limit_message(len(postponed)))
        if task_info:
            task_info.completed += len(postponed)
    total_chunks = (len(codes) + LIST_MAX - 1) // LIST_MAX
    for chunk_num, i in enumerate(range(0, len(codes), LIST_MAX), start=1):
        if cancel_event and cancel_event.is_set():
            break
        if i:
            time.sleep(2.0)
        chunk = codes[i:i + LIST_MAX]
        if task_info:
            task_info.phase = gettext("Chunk %(i)d/%(total)d: %(n)d cache(s) via website") % {
                "i": chunk_num, "total": total_chunks, "n": len(chunk),
            }
        try:
            stats = fetch_and_import_caches(chunk, tag_names=tag_names)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Web cache fetch: chunk %d/%d failed: %s", chunk_num, total_chunks, exc)
            result.failed += len(chunk)
            result.errors.append(str(exc))
        else:
            result.created += stats.created
            result.updated += stats.updated
            result.skipped += stats.locked
            missing = len(chunk) - stats.created - stats.updated - stats.locked
            result.failed += max(missing, len(stats.errors))
            result.errors.extend(stats.errors)
        if task_info:
            task_info.completed += len(chunk)
    return result


def fetch_coords(codes: list[str]) -> dict[str, tuple[float, float]]:
    """Posted coordinates by cache code, read from the list download without importing it."""
    left = _left_today()
    if len(codes) > left:
        logger.warning(_limit_message(len(codes) - left))
        codes = codes[:left]
    wanted = set(codes)
    result: dict[str, tuple[float, float]] = {}
    for i in range(0, len(codes), LIST_MAX):
        if i:
            time.sleep(2.0)
        for element in ET.fromstring(fetch_caches_gpx(codes[i:i + LIST_MAX])).iter():
            if element.tag.rsplit("}", 1)[-1] != "wpt":
                continue
            name = next((c.text for c in element if c.tag.rsplit("}", 1)[-1] == "name"), "") or ""
            if name.strip() in wanted:
                result[name.strip()] = (float(element.get("lat")), float(element.get("lon")))
    return result

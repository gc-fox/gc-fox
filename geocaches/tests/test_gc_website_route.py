"""Functions that fetch GC caches must work without the partner API."""
from unittest.mock import MagicMock, patch

from django.contrib.messages import get_messages
from django.test import TestCase, override_settings
from django.urls import reverse

from geocaches.importers.gpx_common import ImportStats
from geocaches.models import Geocache
from geocaches.sync import gc_access
from geocaches.sync.gc_web import cache_fetch
from geocaches.tasks.update import _full_update, _light_update

FETCH = "geocaches.sync.gc_web.cache_fetch.fetch_and_import_caches"


def _task():
    task = MagicMock(completed=0, total=0)
    task.cancel_event.is_set.return_value = False
    return task


def _cache(code):
    return Geocache.objects.create(gc_code=code, name=code, latitude=48, longitude=9)


@override_settings(HAS_GC_API=False)
class WithoutPartnerApiTests(TestCase):
    def test_import_by_code(self):
        def fake(codes, tag_names=None):
            _cache(codes[0])
            return ImportStats(created=1)

        with patch(FETCH, side_effect=fake) as fetch, \
                patch("geocaches.sync.gc_access.ensure_my_gc_logs") as logs:
            resp = self.client.post(reverse("geocaches:import_by_code"), {"code": "gc12345", "tags": "new"})
        self.assertRedirects(resp, reverse("geocaches:detail", args=["GC12345"]), fetch_redirect_response=False)
        self.assertEqual(fetch.call_args.args[0], ["GC12345"])
        logs.assert_called_once_with("GC12345")

    def test_import_by_code_reports_an_unknown_code(self):
        with patch(FETCH, return_value=ImportStats()):
            resp = self.client.post(reverse("geocaches:import_by_code"), {"code": "GC12345"})
        self.assertContains(resp, "GC12345")
        self.assertIn("GC import failed", resp.context["error"])

    def test_fetch_by_code_list(self):
        with patch(FETCH, return_value=ImportStats(created=2)) as fetch:
            self.client.post(reverse("geocaches:import_by_code_list"), {"codes": "GC11111 GC22222"})
        self.assertEqual(fetch.call_args.args[0], ["GC11111", "GC22222"])

    def test_refresh_one_cache(self):
        _cache("GC12345")
        with patch(FETCH, return_value=ImportStats(updated=1)) as fetch, \
                patch("geocaches.sync.gc_access.ensure_my_gc_logs"):
            resp = self.client.post(reverse("geocaches:refresh", args=["GC12345"]), {"source": "gc"})
        fetch.assert_called_once()
        self.assertEqual([m.level_tag for m in get_messages(resp.wsgi_request)], ["success"])

    def test_bulk_updates(self):
        _cache("GC11111")
        _cache("GC22222")
        for update in (_light_update, _full_update):
            with self.subTest(update.__name__), patch(FETCH, return_value=ImportStats(updated=2)):
                task = _task()
                self.assertEqual(update(Geocache.objects.all(), task)["updated"], 2)
                self.assertEqual(task.completed, 2)

    def test_bulk_update_shows_the_reason_of_a_failure(self):
        _cache("GC11111")
        task = _task()
        with patch(FETCH, side_effect=RuntimeError("no password stored")):
            self.assertEqual(_full_update(Geocache.objects.all(), task)["updated"], 0)
        self.assertIn("no password stored", task.phase)


class RouteChoiceTests(TestCase):
    def test_partner_api_is_used_when_there_is_one(self):
        client = MagicMock()
        client.get_cache.return_value = {"gc_code": "GC12345", "fields": {
            "name": "n", "latitude": 48, "longitude": 9}}
        with override_settings(HAS_GC_API=True), patch(FETCH) as fetch, \
                patch("geocaches.sync.gc_access.get_gc_client", return_value=client):
            gc_access.import_gc_cache("GC12345", tag_names=["a"])
        fetch.assert_not_called()
        self.assertEqual(list(Geocache.objects.get().tags.values_list("name", flat=True)), ["a"])


class FetchAllTests(TestCase):
    @patch("geocaches.sync.rate_limiter.QuotaTracker.WEBSITE_LIMIT", 2000)
    @patch("time.sleep")
    def test_a_failing_list_does_not_stop_the_next_one(self, _sleep):
        codes = [f"GC{i:05d}" for i in range(1500)]
        with patch(FETCH, side_effect=[RuntimeError("boom"), ImportStats(created=499)]):
            result = cache_fetch.fetch_and_import_all(codes)
        self.assertEqual((result.created, result.failed, result.errors), (499, 1001, ["boom"]))

    @patch("geocaches.sync.gc_web.cache_fetch.polite_delay")
    def test_refused_download_mentions_the_membership(self, _delay):
        session = MagicMock()
        session.post.return_value.status_code = 403
        with self.assertRaisesMessage(RuntimeError, "Premium"):
            cache_fetch.download_list_gpx("BM1", csrf_token="t", session=session)

    @patch("geocaches.sync.gc_web.cache_fetch.delete_list")
    @patch("geocaches.sync.gc_web.cache_fetch.create_list", return_value={"referenceCode": "BM1"})
    @patch("geocaches.sync.gc_web.trpc.fetch_csrf_token", return_value="t")
    def test_only_unknown_codes_are_named_and_the_list_is_removed(self, _csrf, _create, delete):
        with patch("geocaches.sync.gc_web.cache_fetch.bulk_add_geocaches",
                   return_value={"successes": [], "failures": [{"referenceCode": "GCBOGUS"}]}), \
                self.assertRaisesMessage(RuntimeError, "GCBOGUS"):
            cache_fetch.fetch_caches_gpx(["GCBOGUS"], session=MagicMock())
        delete.assert_called_once()

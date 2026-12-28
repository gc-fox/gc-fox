"""At most 500 caches a day come from the geocaching.com website."""
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.utils import timezone

from geocaches.importers.gpx_common import ImportStats
from geocaches.models import Geocache
from geocaches.sync.gc_web import cache_fetch
from geocaches.sync.rate_limiter import QuotaTracker
from geocaches.tasks.update import _update_gc_via_website


class DailyLimitTests(TestCase):
    def _fetch(self, codes):
        with patch.object(cache_fetch.trpc, "fetch_csrf_token", return_value="t"), \
                patch.object(cache_fetch, "create_list", return_value={"referenceCode": "BM1"}) as create, \
                patch.object(cache_fetch, "bulk_add_geocaches", return_value={}), \
                patch.object(cache_fetch, "delete_list"), \
                patch.object(cache_fetch, "download_list_gpx", return_value=b"<gpx/>"):
            try:
                cache_fetch.fetch_caches_gpx(codes, session=MagicMock())
            finally:
                self.lists_created = create.call_count

    def test_fetched_caches_are_counted_until_the_limit(self):
        self._fetch(["GC1"] * 499)
        self.assertEqual(QuotaTracker.remaining("gc", "website"), 1)
        with self.assertRaisesMessage(RuntimeError, "at most 500 caches a day"):
            self._fetch(["GC1", "GC2"])
        self.assertEqual(self.lists_created, 0)
        self._fetch(["GC1"])

    def test_refresh_takes_the_longest_untouched_caches_first(self):
        now = timezone.now()
        for code, age in (("GCNEW", 1), ("GCNEVER", None), ("GCOLD", 9)):
            Geocache.objects.create(
                gc_code=code, name=code, latitude=1, longitude=1,
                last_gpx_date=None if age is None else now - timedelta(days=age))
        QuotaTracker.remaining("gc", "website")
        QuotaTracker.consume("gc", "website", 498)
        task = MagicMock(completed=0)
        task.cancel_event.is_set.return_value = False
        with patch.object(cache_fetch, "fetch_and_import_caches", return_value=ImportStats(updated=2)) as fetch:
            updated, error = _update_gc_via_website(["GCNEW", "GCNEVER", "GCOLD"], task)
        self.assertEqual(fetch.call_args.args[0], ["GCNEVER", "GCOLD"])
        self.assertEqual((updated, task.completed), (2, 3))
        self.assertIn("1 cache(s) not fetched", error)

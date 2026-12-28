"""Without a Premium membership geocaching.com refuses some features; say so plainly."""
from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase

from geocaches.sync.gc_web import cache_fetch, ignore_list


class BasicMemberTests(SimpleTestCase):
    def _create_list(self, status):
        error = requests.HTTPError(response=MagicMock(status_code=status))
        with patch.object(cache_fetch.trpc, "mutate", side_effect=error):
            cache_fetch.create_list("x", csrf_token="t", session=MagicMock())

    def test_refused_list_names_the_membership(self):
        for status in (401, 403):
            with self.subTest(status), self.assertRaisesMessage(RuntimeError, "Premium members"):
                self._create_list(status)

    def test_other_errors_stay_as_they_are(self):
        with self.assertRaises(requests.HTTPError):
            self._create_list(500)

    def test_ignore_list_redirects_to_the_lists_page(self):
        session = MagicMock()
        session.get.return_value = MagicMock(
            url="https://www.geocaching.com/plan/lists",
            text='<script id="__NEXT_DATA__">{"props": {"pageProps": {}}}</script>')
        with patch.object(ignore_list, "get_session", return_value=session), \
                self.assertRaisesMessage(RuntimeError, "Premium members"):
            ignore_list.list_ignored_gc_web()

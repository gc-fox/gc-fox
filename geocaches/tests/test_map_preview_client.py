"""geocaching.com is searched through the partner API only, never on the website."""

from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import UserAccount
from geocaches.views.map import _make_preview_client


class TestMakePreviewClient(TestCase):
    @patch("geocaches.sync.gc_access.uses_website", return_value=False)
    def test_area_search_uses_the_partner_api(self, _web):
        with patch("geocaches.sync.gc_access.get_gc_client") as MockClient:
            client = _make_preview_client("gc", "rect")
        self.assertIs(client, MockClient.return_value)

    @patch("geocaches.sync.gc_access.uses_website", return_value=True)
    def test_the_website_is_never_searched(self, _web):
        for region_type in ("rect", "circle", "corridor", "polygon", "criteria"):
            with self.subTest(region_type), self.assertRaisesMessage(RuntimeError, "Pocket Query"):
                _make_preview_client("gc", region_type)

    @patch("geocaches.sync.gc_access.uses_website", return_value=False)
    def test_the_api_cannot_search_by_criteria(self, _web):
        with self.assertRaisesMessage(RuntimeError, "Pocket Query"):
            _make_preview_client("gc", "criteria")

    def test_non_gc_platform_is_unaffected(self):
        with patch("geocaches.sync.oc_client.OCClient") as MockOc:
            client = _make_preview_client("oc_de", "rect")
        self.assertIs(client, MockOc.return_value)

    def test_dialog_offers_gc_only_with_the_partner_api(self):
        for platform in ("gc", "oc_de"):
            UserAccount.objects.create(platform=platform, username="u", user_id="u")
        for website, expected in ((True, {"oc_de"}), (False, {"gc", "oc_de"})):
            with patch("geocaches.sync.gc_access.uses_website", return_value=website):
                data = self.client.get(reverse("geocaches:map_providers")).json()
            self.assertEqual({p["platform"] for p in data["providers"]}, expected)
            self.assertEqual(bool(data["note"]), website)

"""Ignore list page: only report, and only do, what really happened."""

from unittest.mock import patch

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from geocaches.models import Geocache, IgnoreListEntry, IgnoreSource


class IgnoreListViewTest(TestCase):
    def _post(self, name, data, **kwargs):
        r = self.client.post(reverse(f"geocaches:{name}", **kwargs), data)
        return [m.level_tag for m in get_messages(r.wsgi_request)]

    def test_failed_add_is_not_reported_as_success(self):
        with patch("geocaches.views.ignore_lists.add_gc", side_effect=RuntimeError("offline")):
            self.assertEqual(self._post("ignore_lists_add", {"code": "GC1", "targets": ["gc"]}), ["error"])

    def test_opencaching_codes_link_to_their_own_site(self):
        sites = {"OC1": "www.opencaching.de", "OK1": "opencache.uk", "OB1": "www.opencaching.nl", "OU1": "www.opencaching.us"}
        for code in sites:
            IgnoreListEntry.objects.create(code=code, source=IgnoreSource.INTERNAL)
        page = self.client.get(reverse("geocaches:tools_ignore_lists"))
        for code, domain in sites.items():
            self.assertContains(page, f'href="https://{domain}/viewcache.php?wp={code}"')

    def test_move_also_removes_the_entry_on_the_website(self):
        IgnoreListEntry.objects.create(code="GC1", source=IgnoreSource.GC)
        with patch("geocaches.views.ignore_lists.remove_gc") as remove:
            self._post("ignore_lists_bulk_transfer", {"action": "move:internal"})
        remove.assert_called_once_with("GC1")
        self.assertTrue(IgnoreListEntry.objects.filter(source=IgnoreSource.INTERNAL).exists())


class FusedPageTest(TestCase):
    def test_opencaching_code_links_to_its_own_site(self):
        Geocache.objects.create(gc_code="GC1", oc_code="OK1", name="Twin", latitude=51.5, longitude=-0.1)
        page = self.client.get(reverse("geocaches:tools_manage_fused"))
        self.assertContains(page, 'href="https://opencache.uk/viewcache.php?wp=OK1"')

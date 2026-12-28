"""Trackable lists, actions and profile must work without the partner API."""
import json
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from django.urls import reverse

from geocaches.models import Geocache, Trackable
from geocaches.services import trackable_sync
from geocaches.sync import gc_access
from geocaches.sync.gc_web import cache_fetch, profile, trackables as web
from geocaches.sync.gc_web.session import RateLimited
from preferences.models import UserPreference


def _page(props, url="https://www.geocaching.com/live"):
    html = f'<script id="__NEXT_DATA__">{json.dumps({"props": {"pageProps": props}})}</script>'
    return MagicMock(text=html, url=url, ok=True)


def _logs_page(refs, next_target=""):
    rows = "".join(f'<a class="ImageLink" href="/track/details.aspx?TB={r}">x</a>' for r in refs)
    pager = (f"""<td class="PageBuilderWidget"><a href="javascript:__doPostBack('{next_target}','')">"""
             "<b>Next &gt;</b></a></td>") if next_target else ""
    return MagicMock(url="https://www.geocaching.com/my/logs.aspx?s=2&lt=48", text=(
        '<form id="aspnetForm"><input type="hidden" name="__VIEWSTATE" value="vs"></form>'
        f"<table><tr>{pager}</tr></table>{rows}"))


class SessionCase(TestCase):
    def setUp(self):
        self.session = MagicMock()
        for target in (patch.object(web, "get_session", return_value=self.session),
                       patch.object(profile, "get_session", return_value=self.session),
                       patch.object(web, "polite_delay")):
            target.start()
            self.addCleanup(target.stop)


class ListTests(SessionCase):
    def test_own_logs_follow_the_pager_and_drop_repeats(self):
        self.session.get.return_value = _logs_page(["TB1", "TB2"], "ctl00$next")
        self.session.post.return_value = _logs_page(["TB2", "TB3"])
        self.assertEqual(web.list_my_logged_refs_web(48), ["TB1", "TB2", "TB3"])
        self.assertEqual(self.session.post.call_args.kwargs["data"], {
            "__VIEWSTATE": "vs", "__EVENTTARGET": "ctl00$next", "__EVENTARGUMENT": ""})

    def test_inventory_comes_from_a_cache_log_page(self):
        Geocache.objects.create(gc_code="GC1", name="c", latitude=48, longitude=9, status="Active")
        self.session.get.return_value = _page({"totalTrackables": 1, "trackables": [
            {"referenceCode": "TB1", "name": "Coin", "trackingNumber": "ABC", "trackableType": {"name": "Geocoin"}}]})
        row = web.GCWebTrackableClient().get_my_inventory()[0]
        self.assertEqual((row["reference_code"], row["tracking_number"], row["type_name"]), ("TB1", "ABC", "Geocoin"))

    def test_incomplete_or_missing_log_page_falls_back_to_the_list(self):
        rows = [{"guid": "g1", "name": "Coin"}]
        with patch.object(web, "list_inventory_web", return_value=rows), \
                patch.object(web, "resolve_trackable_web", return_value={"reference_code": "TB1"}) as resolve:
            for _ in range(2):
                self.assertEqual(web.GCWebTrackableClient().get_my_inventory()[0]["reference_code"], "TB1")
        resolve.assert_called_once()
        self.assertEqual(UserPreference.get("gc_trackable_codes"), {"g1": "TB1"})

    def test_verify_reports_the_cache_a_trackable_is_in(self):
        with patch.object(web, "resolve_trackable_web", return_value={"reference_code": "TB1", "name": "n"}), \
                patch.object(web, "get_trackable_web", return_value={"currentGeocache": {"referenceCode": "GC1"}}):
            data = web.GCWebTrackableClient().verify_tracking_code("ABC")
        self.assertEqual(data["current_geocache_code"], "GC1")


@override_settings(HAS_GC_API=False)
class ViewTests(SessionCase):
    def test_sync_plan_and_inventory(self):
        row = {"reference_code": "TB1", "name": "n", "icon_url": "", "tracking_number": "", "type_name": ""}
        cls = web.GCWebTrackableClient
        with patch.object(cls, "get_my_inventory", return_value=[row]), \
                patch.object(cls, "get_my_collection", return_value=[row]), \
                patch.object(cls, "get_owned_trackables", return_value=[]):
            plan = self.client.post(reverse("geocaches:trackable_sync_plan"), {"scope": "mine"}).json()
            inventory = self.client.get(reverse("geocaches:trackable_inventory")).json()
        self.assertEqual(plan["refs"], ["TB1"])
        self.assertEqual(inventory["items"][0]["reference_code"], "TB1")

    def test_action_is_logged_on_the_website(self):
        Trackable.objects.create(reference_code="TB1", name="n")
        with patch.object(web, "submit_trackable_log_web", return_value={"logReferenceCode": "TL1"}) as submit, \
                patch.object(trackable_sync, "sync_trackable", side_effect=RuntimeError("offline")):
            resp = self.client.post(
                reverse("geocaches:trackable_action", args=["TB1"]), {"action": "move_to_collection"})
        self.assertTrue(resp.json()["ok"])
        self.assertEqual(submit.call_args.args[:2], ("TB1", "Move To Collection"))

    def test_bulk_sync_is_told_to_stop_when_the_site_keeps_refusing(self):
        with patch.object(trackable_sync, "sync_trackable", side_effect=RateLimited("429")):
            data = self.client.post(reverse("geocaches:trackable_sync_one"), {"ref": "TB1"}).json()
        self.assertTrue(data["stop"])

    def test_plan_repeats_recent_trackables_without_details(self):
        Trackable.objects.create(reference_code="TB1", name="n", origin="Germany")
        Trackable.objects.create(reference_code="TB2", name="n")
        with patch.object(web.GCWebTrackableClient, "get_my_discovered_refs", return_value=["TB1", "TB2"]):
            plan = self.client.post(reverse("geocaches:trackable_sync_plan"), {"scope": "discovered"}).json()
        self.assertEqual((plan["refs"], plan["skipped"], plan["incomplete"]), (["TB2"], 1, False))

    def test_plan_reports_an_incomplete_list(self):
        rows = [{"guid": "g1", "name": "a"}, {"guid": "g2", "name": "b"}]
        UserPreference.set("gc_trackable_codes", {"g2": "TB2"})
        cls = web.GCWebTrackableClient
        with patch.object(cls, "get_my_inventory", return_value=[]), \
                patch.object(cls, "get_owned_trackables", return_value=[]), \
                patch.object(web, "list_collection_web", return_value=rows), \
                patch.object(web, "resolve_trackable_web", side_effect=RateLimited("429")):
            plan = self.client.post(reverse("geocaches:trackable_sync_plan"), {"scope": "mine"}).json()
        self.assertEqual((plan["refs"], plan["incomplete"]), (["TB2"], True))

    def test_locations_are_resolved_without_importing(self):
        tb = Trackable.objects.create(reference_code="TB1", name="n", current_geocache_code="GC1")
        gpx = (b'<gpx xmlns="http://www.topografix.com/GPX/1/0"><wpt lat="48.5" lon="9.25"><name>GC1</name></wpt>'
               b'<wpt lat="1" lon="1"><name>P0GC1</name></wpt></gpx>')
        with patch.object(cache_fetch, "fetch_caches_gpx", return_value=gpx):
            self.assertEqual(trackable_sync.resolve_tb_locations(), {"resolved": 1, "total_missing": 1})
        tb.refresh_from_db()
        self.assertEqual((tb.current_lat, tb.current_lon), (48.5, 9.25))
        self.assertFalse(Geocache.objects.exists())

    def test_profile(self):
        self.session.get.return_value = _page({"gcUser": {
            "username": "u", "findCount": 7, "membershipLevel": 3, "homeCoordinate": None}})
        data = gc_access.get_my_gc_profile()
        self.assertEqual((data["find_count"], data["membership_level"], data["home_lat"]), (7, 3, None))


class HolderLookupTests(TestCase):
    def test_lists_are_read_only_when_the_holder_could_be_me(self):
        from accounts.models import UserAccount
        self.assertTrue(trackable_sync._may_be_me("Anyone"))
        UserAccount.objects.create(platform="gc", username="Me", user_id="me")
        self.assertTrue(trackable_sync._may_be_me("me"))
        self.assertFalse(trackable_sync._may_be_me("Other"))

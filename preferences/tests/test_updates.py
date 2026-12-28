from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from preferences.models import UserPreference
from preferences.services import updates


class VersionTests(SimpleTestCase):
    def test_order(self):
        for new, old in (("v0.9.0", "v0.9.0-rc5"), ("v0.9.0-rc10", "v0.9.0-rc9"), ("v0.10.0", "v0.9.9")):
            self.assertTrue(updates.is_newer(new, old), (new, old))
            self.assertFalse(updates.is_newer(old, new), (old, new))
        for new, old in (("v1.0.0", "v1.0.0"), ("v1.0.0", "dev"), ("", "v1.0.0"), ("v9<script>", "v1.0.0")):
            self.assertFalse(updates.is_newer(new, old), (new, old))


@override_settings(APP_VERSION="v1.0.0", DEBUG=False)
class UpdateNoticeTests(TestCase):
    def setUp(self):
        latest = patch.object(updates, "_latest", "")
        latest.start()
        self.addCleanup(latest.stop)

    def _check(self, **answer):
        with patch.object(updates.requests, "get", **answer) as get:
            updates.check_now()
        return get

    def _release(self, tag):
        return {"return_value": MagicMock(json=lambda: {"tag_name": tag})}

    def test_notice_links_to_the_right_download(self):
        get = self._check(**self._release("v1.1.0"))
        self.assertEqual(get.call_args.kwargs["headers"]["User-Agent"], "gc-fox/v1.0.0")
        with patch.object(updates.platform, "system", return_value="Linux"):
            resp = self.client.get(reverse("preferences:about"))
        self.assertContains(resp, "/releases/download/v1.1.0/gc-fox-linux.tar.gz")
        self.assertContains(resp, 'id="nav-update"')

    def test_nothing_shown_without_a_newer_release(self):
        self._check(**self._release("v1.0.0"))
        self.assertNotContains(self.client.get(reverse("preferences:about")), 'id="nav-update"')
        self._check(side_effect=requests.ConnectionError())
        self.assertIsNone(updates.available_update())

    def test_can_be_switched_off(self):
        self._check(**self._release("v1.1.0"))
        self.client.post(reverse("preferences:save_prefs"), {})
        self.assertFalse(UserPreference.get("update_check"))
        with override_settings(TASKS_RUN_SYNC=False), patch.object(updates.threading, "Thread") as thread:
            self.assertIsNone(updates.available_update())
        thread.assert_not_called()

    def test_checks_once_a_day(self):
        with override_settings(TASKS_RUN_SYNC=False), patch.object(updates.threading, "Thread") as thread, \
                patch.object(updates, "_next_check", float("-inf")):
            updates.available_update()
            updates.available_update()
        thread.assert_called_once()

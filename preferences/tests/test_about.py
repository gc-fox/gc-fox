from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse


class HelpPageTests(TestCase):
    @override_settings(APP_VERSION="v9.8.7", DEBUG=False)
    @patch("preferences.views.about._system", return_value="Windows 11")
    def test_bug_link_carries_version_and_system_only(self, _system):
        resp = self.client.get(reverse("preferences:about"))
        self.assertContains(resp, "v9.8.7")
        self.assertEqual(
            resp.context["bug_url"].split("?")[1], "template=bug_report.yml&version=v9.8.7&system=Windows+11")

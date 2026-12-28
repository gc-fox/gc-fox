"""gc-fox names itself openly on every geocaching site."""
from unittest.mock import patch

from django.test import SimpleTestCase

from accounts import oc_web_session
from accounts.user_agent import USER_AGENT
from geocaches.sync.gc_web import session as gc_session


class Stop(Exception):
    pass


class IdentificationTests(SimpleTestCase):
    def test_names_the_program_and_no_browser(self):
        self.assertIn("gc-fox/", USER_AGENT)
        self.assertNotIn("Chrome", USER_AGENT)

    def test_website_sessions_use_it(self):
        def send(session, request, **kwargs):
            self.assertEqual(request.headers["User-Agent"], USER_AGENT)
            raise Stop

        with patch("requests.Session.send", send), patch.object(gc_session, "_require_consent"), \
                patch.object(oc_web_session, "_get_credentials", return_value=("u", "p")):
            with self.assertRaises(Stop):
                gc_session._login_as("u", "p")
            with self.assertRaises(Stop):
                oc_web_session._login("oc_uk")

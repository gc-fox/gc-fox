from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from geocaches.sync.gc_web import session as web
from preferences.models import UserPreference


def _session(url=web._GC_API_TOKEN_URL, ok=True, error=None):
    s = MagicMock()
    s.get.return_value = MagicMock(url=url, ok=ok)
    s.get.side_effect = error
    return s


class SessionRenewalTests(SimpleTestCase):
    def setUp(self):
        self.addCleanup(web.reset_session)
        self.fresh = MagicMock(name="fresh")
        login = patch.object(web, "_login", return_value=self.fresh)
        self.login = login.start()
        self.addCleanup(login.stop)

    def _stored(self, session, age):
        web._session = session
        web._checked_at = web.time.monotonic() - age
        return session

    def test_recently_checked_session_is_reused_without_a_request(self):
        s = self._stored(_session(), age=1)
        self.assertIs(web.get_session(), s)
        s.get.assert_not_called()

    def test_old_but_valid_session_is_kept(self):
        s = self._stored(_session(), age=web._CHECK_INTERVAL + 1)
        self.assertIs(web.get_session(), s)
        self.assertIs(web.get_session(), s)
        s.get.assert_called_once()
        self.login.assert_not_called()

    def test_expired_or_broken_session_logs_in_again(self):
        for s in (_session(url="https://www.geocaching.com/account/signin?ReturnUrl=x"),
                  _session(ok=False), _session(error=requests.ConnectionError())):
            with self.subTest(s.get.return_value.url):
                self._stored(s, age=web._CHECK_INTERVAL + 1)
                self.assertIs(web.get_session(), self.fresh)


class ConsentTests(TestCase):
    def setUp(self):
        self.addCleanup(web.reset_session)
        web.reset_session()

    def test_no_request_without_consent(self):
        with patch.object(web, "_get_gc_credentials", return_value=("u", "p")), \
                patch.object(web.requests, "Session") as session:
            with self.assertRaisesMessage(web.ConsentMissing, "Settings > Accounts"):
                web.get_session()
            self.assertFalse(web.test_credentials("u", "p")[0])
        session.assert_not_called()

    def test_consent_is_given_and_withdrawn_in_the_settings(self):
        for value, allowed in (("1", True), ("0", False), ("1", True), ("", False)):
            web._session = MagicMock()
            self.client.post(reverse("accounts:website_access"), {"allow": value})
            self.assertIs(web.website_allowed(), allowed)
            self.assertIsNone(web._session)


class CredentialTestTests(TestCase):
    def setUp(self):
        UserPreference.set(web.CONSENT_KEY, True)

    def _login_session(self, final_url):
        s = MagicMock()
        s.get.return_value.text = '<input name="__RequestVerificationToken" value="t">'
        s.post.return_value.url = final_url
        return patch.object(web.requests, "Session", return_value=s)

    def test_result_follows_the_redirect(self):
        with self._login_session("https://www.geocaching.com/play"):
            self.assertEqual(web.test_credentials("u", "p"), (True, "Credentials valid"))
        with self._login_session(web._GC_LOGIN_URL):
            self.assertEqual(web.test_credentials("u", "p"), (False, "Invalid credentials"))

    def test_shared_session_is_left_alone(self):
        self.addCleanup(web.reset_session)
        web._session = shared = MagicMock()
        with self._login_session(web._GC_LOGIN_URL):
            web.test_credentials("u", "wrong")
        self.assertIs(web._session, shared)

    @override_settings(HAS_GC_API=False)
    def test_button_works_without_the_partner_api(self):
        from accounts.models import UserAccount
        acct = UserAccount.objects.create(platform="gc", username="u", user_id="u")
        with patch("accounts.keyring_util.get_password", return_value="p"), \
                self._login_session("https://www.geocaching.com/play"):
            resp = self.client.post(reverse("accounts:account_test_password"), {"acct_id": acct.pk})
        self.assertContains(resp, "Credentials valid")


class RateLimitTests(SimpleTestCase):
    def setUp(self):
        self.session = requests.Session()
        self.session.mount("https://", web._WebsiteAdapter())
        for target in (patch.object(web, "_track_next", 0.0), patch.object(web, "_next", 0.0),
                       patch.dict(web._blocked, clear=True)):
            target.start()
            self.addCleanup(target.stop)
        sleep = patch.object(web.time, "sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def _get(self, path, status):
        def answer(request, **kwargs):
            resp = requests.Response()
            resp.status_code, resp.url, resp.request, resp.raw = status, request.url, request, MagicMock()
            return resp
        with patch.object(web.HTTPAdapter, "send", side_effect=answer) as send:
            try:
                return self.session.get("https://www.geocaching.com" + path)
            finally:
                self.requests_sent = send.call_count

    def test_refused_page_is_left_alone_for_a_while(self):
        with self.assertRaisesMessage(web.RateLimited, "limiting requests"):
            self._get("/track/details.aspx?tracker=TB1", 429)
        with self.assertRaises(web.RateLimited):
            self._get("/track/details.aspx?tracker=TB2", 200)
        self.assertEqual(self.requests_sent, 0)
        self.assertEqual(self._get("/my/inventory.aspx", 200).status_code, 200)
        web._blocked["/track/details.aspx"] = 0.0
        self.assertEqual(self._get("/track/details.aspx?tracker=TB2", 200).status_code, 200)

    def test_refused_login_check_does_not_log_in_again(self):
        self.assertTrue(web._is_logged_in(_session(error=web.RateLimited())))

    def test_trackable_pages_are_spaced_out(self):
        self._get("/track/details.aspx", 200)
        self.sleep.assert_not_called()
        self._get("/track/details.aspx", 200)
        self.assertGreater(self.sleep.call_args.args[0], web._INTERVAL - 1)

    def test_other_pages_are_spaced_out_after_a_short_burst(self):
        with patch.object(web.time, "monotonic", return_value=1000.0):
            for _ in range(web._BURST):
                self._get("/play", 200)
            self.sleep.assert_not_called()
            self._get("/play", 200)
            self._get("/play", 200)
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [web._INTERVAL, 2 * web._INTERVAL])

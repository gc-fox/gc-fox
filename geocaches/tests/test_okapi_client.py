from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from accounts import okapi_client


class LoginAddressTest(SimpleTestCase):
    def _post_url(self, platform):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value = b'<a href="/logout">x</a>'
        with patch("urllib.request.build_opener", return_value=opener):
            valid, _ = okapi_client.test_credentials(platform, "user", "secret")
        self.assertTrue(valid)
        return opener.open.call_args.args[0].full_url

    def test_each_node_gets_its_own_login_address(self):
        self.assertTrue(self._post_url("oc_de").endswith("/login.php"))
        for platform in ("oc_nl", "oc_pl", "oc_uk", "oc_us"):
            with self.subTest(platform):
                self.assertTrue(self._post_url(platform).endswith("/UserAuthorization/login"))


class UserAgentTest(SimpleTestCase):
    """opencache.uk answers Python's default User-Agent with 403."""

    def test_get_requests_identify_themselves(self):
        with patch("urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"{}"
            okapi_client.lookup_user_by_username("oc_uk", "key", "user")
            okapi_client.validate_oauth_token("oc_uk", "key", "secret", "token", "token-secret")
        self.assertEqual(urlopen.call_count, 2)
        for call in urlopen.call_args_list:
            self.assertIn("gc-fox", call.args[0].get_header("User-agent"))

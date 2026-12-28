"""A computer without a password store (some Linux systems) must stay usable."""
import keyring
from django.test import TestCase
from django.urls import reverse
from keyring.backends import fail

from accounts import keyring_util
from accounts.models import UserAccount
from preferences.context_processors import invalidate_connected_platforms_cache


class NoPasswordStoreTests(TestCase):
    def setUp(self):
        self.addCleanup(keyring.set_keyring, keyring.get_keyring())
        self.addCleanup(invalidate_connected_platforms_cache)
        keyring.set_keyring(fail.Keyring())

    def test_saving_reports_it_and_the_pages_still_open(self):
        resp = self.client.post(reverse("accounts:login_account"), {
            "login_platform": "gc", "login_username": "u", "login_password": "p", "login_store_password": "1"},
            follow=True)
        self.assertContains(resp, "no password store")
        self.assertTrue(UserAccount.objects.filter(username="u").exists())
        self.assertIsNone(keyring_util.get_password("gc", "u"))
        self.assertIsNone(keyring_util.get_oauth_token("oc_de", "1"))
        invalidate_connected_platforms_cache()
        self.assertEqual(self.client.get(reverse("preferences:about")).status_code, 200)

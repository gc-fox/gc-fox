import os
import ssl
from unittest import mock

import certifi
from django.test import SimpleTestCase

from gcfox.certs import use_bundled_certificates


def _paths(cafile=None, capath=None):
    return mock.Mock(cafile=cafile, capath=capath)


class BundledCertificatesTests(SimpleTestCase):
    def _run(self, platform, paths, env=None):
        with mock.patch.dict(os.environ, env or {}), \
                mock.patch("gcfox.certs.sys.platform", platform), \
                mock.patch("gcfox.certs.ssl.get_default_verify_paths", return_value=paths):
            if not env:
                os.environ.pop("SSL_CERT_FILE", None)
            use_bundled_certificates()
            return os.environ.get("SSL_CERT_FILE")

    def test_windows_always_gets_the_list(self):
        self.assertEqual(self._run("win32", _paths(cafile="x")), certifi.where())

    def test_system_without_a_list_gets_it(self):
        self.assertEqual(self._run("linux", _paths()), certifi.where())

    def test_system_list_is_kept(self):
        self.assertIsNone(self._run("linux", _paths(capath="/etc/ssl/certs")))

    def test_own_setting_wins(self):
        self.assertEqual(self._run("win32", _paths(), {"SSL_CERT_FILE": "own.pem"}), "own.pem")

    def test_default_context_has_roots_on_a_fresh_windows(self):
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": certifi.where()}), \
                mock.patch.object(ssl, "enum_certificates", return_value=[], create=True):
            self.assertGreater(ssl.create_default_context().cert_store_stats()["x509_ca"], 50)

"""Give urllib a complete list of root certificates.

A fresh Windows downloads most root certificates only when one of its own programs needs them, and
Python reads just what is already stored. The OpenSSL inside a macOS or Linux release build may look
for the system's list in a folder that does not exist there. `requests` brings its own list
(certifi), so without this only the urllib calls fail, with CERTIFICATE_VERIFY_FAILED.
"""

import os
import ssl
import sys

import certifi


def use_bundled_certificates() -> None:
    """Add certifi's list to the Windows store; elsewhere use it only if the system has none."""
    paths = ssl.get_default_verify_paths()
    if sys.platform == "win32" or not (paths.cafile or paths.capath):
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())

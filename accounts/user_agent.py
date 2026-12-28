"""How gc-fox identifies itself to geocaching.com and the Opencaching sites.

It names the program openly instead of imitating a browser. The "Mozilla/5.0 (compatible; ...)"
form matters: opencache.uk (Cloudflare) refuses Python's default. ``scripts/probe_web.py``
checks before every release that all sites still accept it.
"""
from django.conf import settings

USER_AGENT = (
    f"Mozilla/5.0 (compatible; gc-fox/{settings.APP_VERSION.removeprefix('v')}; "
    "+https://gc-fox.spazierenmitziel.online)"
)

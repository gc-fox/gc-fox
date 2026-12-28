import platform
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import render

_REPO = "https://github.com/gc-fox/gc-fox"


def _system() -> str:
    if platform.system() == "Darwin":
        return f"macOS {platform.mac_ver()[0]}"
    return f"{platform.system()} {platform.release()}"


def about_view(request):
    version = settings.APP_VERSION + (" (debug)" if settings.DEBUG and settings.APP_VERSION != "dev" else "")
    system = _system()
    return render(request, "preferences/about.html", {
        "version": version,
        "system": system,
        "log_file": settings.LOG_DIR / "gc-fox.log",
        "bug_url": f"{_REPO}/issues/new?" + urlencode(
            {"template": "bug_report.yml", "version": version, "system": system}),
        "question_url": f"{_REPO}/discussions/new?category=q-a",
        "idea_url": f"{_REPO}/discussions/new?category=ideas",
        "discussions_url": f"{_REPO}/discussions",
        "translation_url": f"{_REPO}/issues/new?template=translation.yml",
        "contributing_url": f"{_REPO}/blob/main/CONTRIBUTING.md",
    })

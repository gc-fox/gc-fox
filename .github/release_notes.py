#!/usr/bin/env python3
"""Write the text of a release page: the CHANGELOG.md section plus release_body.md.

Usage: python .github/release_notes.py <tag> [output_file]

A test version (v1.2.0-rc3) uses the section of the version it leads to, if there is
one. A normal release without its own section is an error (prepare_publish.sh checks
that before publishing). Stdlib only.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def section(changelog: str, version: str) -> str:
    m = re.search(rf"^## {re.escape(version)}\s*\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ""


def main() -> int:
    tag = sys.argv[1]
    version, _, pre = tag.removeprefix("v").partition("-")
    news = section((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version)
    if not news and not pre:
        print(f"ERROR: CHANGELOG.md has no section '## {version}'.", file=sys.stderr)
        return 1
    parts = [f"## What's new in {version}\n\n{news}\n"] if news else []
    if pre:
        parts.insert(0, f"> **Test version {tag}**, not meant for everyday use.\n")
    parts.append((ROOT / ".github" / "release_body.md").read_text(encoding="utf-8").replace("{tag}", tag))
    text = "\n".join(parts)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

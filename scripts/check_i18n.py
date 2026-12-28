"""Pre-commit guard for i18n: catch unextracted strings, missing translations, and fuzzy entries.

Three checks:
  1. Extraction freshness — runs `makemessages` for both `django` and `djangojs`
     domains, then compares the freshly-extracted msgid set against the committed
     .po files. Fails if any new msgid appears (= developer added a wrapped
     string but didn't run `makemessages`).
  2. Translation coverage — scans the committed `locale/de/LC_MESSAGES/*.po`
     files and fails if any active (non-obsolete) msgid has an empty msgstr.
  3. No fuzzy entries — fails if any active (non-obsolete) entry in any .po file
     carries the `#, fuzzy` flag. `msgfmt` silently skips fuzzy entries, so
     leaving them in ships an English string for what looks like a translated UI.

Always restores the .po files to their committed state, even on failure.

Pass `--skip-extract` to run only the translation-coverage + fuzzy checks (fast).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

LOCALES = ("en", "de")
DOMAINS = ("django", "djangojs")
TRANSLATED_LOCALES = ("de",)  # locales where empty msgstr is a failure

MAKEMESSAGES_IGNORES = (
    "--ignore=data",
    "--ignore=.venv",
    "--ignore=node_modules",
    "--ignore=static/vendor",
    "--ignore=scripts",
)


def extract_msgids(po_path: Path) -> set[str]:
    """Return the set of active (non-obsolete) msgids in a .po file."""
    if not po_path.exists():
        return set()
    content = po_path.read_text(encoding="utf-8")
    msgids: set[str] = set()
    for i, entry in enumerate(content.split("\n\n")):
        if i == 0:
            continue  # header
        if not any(line.startswith(("msgid ", "msgid\t")) for line in entry.split("\n")):
            continue  # obsolete or comment-only entry
        m = re.search(
            r'^msgid\s+("(?:[^"\\]|\\.)*")(?:\n"(?:[^"\\]|\\.)*")*',
            entry,
            re.MULTILINE,
        )
        if not m:
            continue
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(0))
        full = "".join(parts)
        if full:
            msgids.add(full)
    return msgids


def find_untranslated(po_path: Path) -> list[str]:
    """Return msgids whose msgstr is empty (skipping obsolete entries and headers)."""
    if not po_path.exists():
        return []
    content = po_path.read_text(encoding="utf-8")
    untranslated: list[str] = []
    for i, entry in enumerate(content.split("\n\n")):
        if i == 0:
            continue
        lines = entry.split("\n")
        if not any(line.startswith(("msgid ", "msgid\t")) for line in lines):
            continue

        msgid_match = re.search(
            r'^msgid\s+("(?:[^"\\]|\\.)*")(?:\n"(?:[^"\\]|\\.)*")*',
            entry,
            re.MULTILINE,
        )
        if not msgid_match:
            continue
        msgid = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', msgid_match.group(0)))
        if not msgid:
            continue

        # Plural form: msgstr[0] / msgstr[1]
        plural_match = re.search(r"^msgid_plural\s+", entry, re.MULTILINE)
        if plural_match:
            for plural_msgstr in re.finditer(
                r'^msgstr\[\d+\]\s+("(?:[^"\\]|\\.)*")(?:\n"(?:[^"\\]|\\.)*")*',
                entry,
                re.MULTILINE,
            ):
                translation = "".join(
                    re.findall(r'"((?:[^"\\]|\\.)*)"', plural_msgstr.group(0))
                )
                if not translation:
                    untranslated.append(msgid)
                    break
            continue

        # Singular form
        msgstr_match = re.search(
            r'^msgstr\s+("(?:[^"\\]|\\.)*")(?:\n"(?:[^"\\]|\\.)*")*',
            entry,
            re.MULTILINE,
        )
        if not msgstr_match:
            continue
        translation = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', msgstr_match.group(0)))
        if not translation:
            untranslated.append(msgid)
    return untranslated


def find_fuzzy(po_path: Path) -> list[str]:
    """Return msgids of active (non-obsolete) entries flagged `#, fuzzy`.

    The header entry is included as `<header>` if fuzzy — its fuzzy flag means
    `msgfmt` may refuse to compile the catalog at all.
    """
    if not po_path.exists():
        return []
    content = po_path.read_text(encoding="utf-8")
    fuzzy: list[str] = []
    for entry in content.split("\n\n"):
        lines = entry.split("\n")
        # fuzzy flag lives on a `#, ...` line. Other flags (python-format,
        # javascript-format) can share the line: `#, fuzzy, python-format`.
        if not any(re.match(r"#,\s*(?:[^\n,]+,\s*)*fuzzy\b", line) for line in lines):
            continue
        # Skip fully obsolete entries — their msgid lines are `#~ msgid ...`.
        if not any(line.startswith(("msgid ", "msgid\t")) for line in lines):
            continue
        m = re.search(
            r'^msgid\s+("(?:[^"\\]|\\.)*")(?:\n"(?:[^"\\]|\\.)*")*',
            entry,
            re.MULTILINE,
        )
        if not m:
            continue
        msgid = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(0)))
        fuzzy.append(msgid if msgid else "<header>")
    return fuzzy


def po_paths(project_root: Path) -> list[Path]:
    return [
        project_root / "locale" / loc / "LC_MESSAGES" / f"{dom}.po"
        for loc in LOCALES
        for dom in DOMAINS
    ]


def run_makemessages(project_root: Path, domain: str) -> tuple[int, str]:
    cmd = [
        "uv", "run", "--no-sync",
        "python", "manage.py", "makemessages",
        *MAKEMESSAGES_IGNORES,
    ]
    if domain != "django":
        cmd.extend(["-d", domain])
    for loc in LOCALES:
        cmd.extend(["-l", loc])
    result = subprocess.run(cmd, cwd=project_root, capture_output=True, text=True)
    return result.returncode, result.stderr or result.stdout


def check_extraction(project_root: Path) -> list[tuple[Path, set[str]]]:
    """Run makemessages and compare; always restore. Returns list of (po, new_msgids)."""
    paths = po_paths(project_root)
    backups: dict[Path, bytes] = {p: p.read_bytes() for p in paths if p.exists()}
    before: dict[Path, set[str]] = {p: extract_msgids(p) for p in paths}

    try:
        for domain in DOMAINS:
            code, output = run_makemessages(project_root, domain)
            if code != 0:
                print(f"  makemessages -d {domain} failed:", file=sys.stderr)
                print(output, file=sys.stderr)
                return [(Path("<makemessages>"), {"makemessages run failed"})]

        diffs: list[tuple[Path, set[str]]] = []
        for p in paths:
            after = extract_msgids(p)
            new = after - before[p]
            if new:
                diffs.append((p, new))
        return diffs
    finally:
        for p, data in backups.items():
            p.write_bytes(data)
        # Remove any .po file that didn't exist before but was created by makemessages
        for p in paths:
            if p.exists() and p not in backups:
                p.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-extract",
        action="store_true",
        help="Skip the slow extraction-freshness check (only verify translation coverage).",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    failures = 0

    # Check 1: extraction freshness (slow)
    if not args.skip_extract:
        diffs = check_extraction(project_root)
        if diffs:
            failures += 1
            print("[i18n] ERROR: source has wrapped strings not in .po files.")
            print("       Run:")
            print(
                "         uv run python manage.py makemessages -l en -l de "
                "--ignore=data --ignore=.venv --ignore=node_modules --ignore=static/vendor"
            )
            print(
                "         uv run python manage.py makemessages -d djangojs -l en -l de "
                "--ignore=data --ignore=.venv --ignore=node_modules --ignore=static/vendor"
            )
            print("       Then translate any new msgstr entries and re-stage.")
            print()
            for po, new_msgids in diffs:
                print(f"  {po.relative_to(project_root)}:")
                for msgid in sorted(new_msgids):
                    print(f"    + {msgid!r}")
            print()

    # Check 2: translation coverage for German locales
    for loc in TRANSLATED_LOCALES:
        for dom in DOMAINS:
            po = project_root / "locale" / loc / "LC_MESSAGES" / f"{dom}.po"
            untranslated = find_untranslated(po)
            if untranslated:
                failures += 1
                print(
                    f"[i18n] ERROR: {po.relative_to(project_root)} has "
                    f"{len(untranslated)} untranslated msgid(s):"
                )
                for msgid in untranslated[:10]:
                    print(f"    {msgid!r}")
                if len(untranslated) > 10:
                    print(f"    ... and {len(untranslated) - 10} more")
                print()

    # Check 3: no fuzzy entries in any .po (msgfmt skips them silently)
    for loc in LOCALES:
        for dom in DOMAINS:
            po = project_root / "locale" / loc / "LC_MESSAGES" / f"{dom}.po"
            fuzzy_entries = find_fuzzy(po)
            if fuzzy_entries:
                failures += 1
                print(
                    f"[i18n] ERROR: {po.relative_to(project_root)} has "
                    f"{len(fuzzy_entries)} fuzzy entry(ies) — msgfmt will skip them."
                )
                print("       Review each, fix or accept the msgstr, then remove the `#, fuzzy` line.")
                for msgid in fuzzy_entries[:10]:
                    print(f"    {msgid!r}")
                if len(fuzzy_entries) > 10:
                    print(f"    ... and {len(fuzzy_entries) - 10} more")
                print()

    if failures:
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

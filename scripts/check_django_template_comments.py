"""Pre-commit guard: catch multi-line Django template comments.

Django's ``{# ... #}`` syntax is **single-line only**. If the closing ``#}``
is on a different line from the opening ``{#``, Django treats the opener as
literal text and the comment content leaks into the rendered HTML. The
failure is silent — the page just shows unexpected gibberish where the
developer expected nothing.

Multi-line comments must use ``{% comment %}...{% endcomment %}``.

This script scans the file paths given as arguments and reports any line
where a ``{#`` is not closed by ``#}`` on the same line.  It deliberately
doesn't try to parse nested ``{% verbatim %}`` blocks or detect ``{#``
inside JS string literals — those are rare enough that the very occasional
false positive can be skipped with ``git commit --no-verify``.

Usage:
    python scripts/check_django_template_comments.py path/to/file.html ...

Exit code 0 = clean, 1 = at least one violation reported.
"""

from __future__ import annotations

import sys
from pathlib import Path


def find_unclosed_comments(text: str) -> list[tuple[int, str]]:
    """Return ``(line_no, line)`` pairs for every line that opens ``{#``
    without closing ``#}`` on the same line."""
    violations: list[tuple[int, str]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        pos = 0
        while True:
            open_idx = line.find("{#", pos)
            if open_idx == -1:
                break
            close_idx = line.find("#}", open_idx + 2)
            if close_idx == -1:
                violations.append((line_no, line.rstrip()))
                break  # one report per offending line is enough
            pos = close_idx + 2
    return violations


def check_path(path: Path) -> list[tuple[int, str]]:
    if not path.exists() or path.suffix.lower() != ".html":
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return find_unclosed_comments(text)


def main(argv: list[str]) -> int:
    if not argv:
        return 0
    any_bad = False
    for arg in argv:
        path = Path(arg)
        bad = check_path(path)
        if not bad:
            continue
        any_bad = True
        print(
            f"{path}: multi-line {{# ... #}} comment(s) detected — "
            f"use {{% comment %}}...{{% endcomment %}} instead",
        )
        for line_no, line in bad:
            snippet = line if len(line) <= 120 else line[:117] + "..."
            print(f"  line {line_no}: {snippet}")
    return 1 if any_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

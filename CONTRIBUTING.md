# Contributing to gc-fox

Thank you for your interest in contributing. gc-fox is an early-stage project and outside contributions are welcome — especially bug fixes, usability improvements, and translations.

---

## Before you start

- **Bugs:** open a [bug report](https://github.com/gc-fox/gc-fox/issues/new?template=bug_report.yml).
- **Questions, ideas, larger changes:** open a [Discussion](https://github.com/gc-fox/gc-fox/discussions) before you write code. It avoids wasted effort if a change doesn't fit the project's direction.
- **Security problems:** see [SECURITY.md](SECURITY.md).

English and German are both fine.

**CLA:** Before your first PR is merged you will be asked to agree to the [Contributor License Agreement](CLA.md). You retain copyright; the CLA gives the maintainer the right to use and relicense your contribution. Just tick the box in the pull request template.

---

## Development setup

Requires **Python 3.14+** and [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/gc-fox/gc-fox.git
cd gc-fox
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Open `http://127.0.0.1:8000`. The admin is at `/admin/` — create a superuser with `uv run python manage.py createsuperuser`.

Enable the pre-commit hook (runs linting, Django checks, JS tests, and i18n validation):

```bash
git config core.hooksPath .githooks
```

---

## Making changes

**Branch from `main`, one feature or fix per branch.**

Commit style — [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: short description
fix: short description
chore: short description
docs: short description
```

### Code style

- Linting: `uv run ruff check .` — auto-fix with `uv run ruff check --fix .`
- No unnecessary comments, no over-engineering. Match the scope of the change.
- Don't add features, abstractions, or error handling beyond what the fix requires.

### Tests

- JS smoke tests: `npm run test:js`
- The pre-commit hook runs all checks automatically. Do not use `--no-verify`.

### Translations

gc-fox ships in English and German (and other languages in the Future). If your change adds or modifies any user-facing string:

- Wrap it with the appropriate Django i18n helper (`_()`, `{% trans %}`, `gettext()`, etc.)
- Add the German translation in `locale/de/LC_MESSAGES/django.po` in the same commit — don't leave `msgstr` empty.
- If German (or future other languages) are not your native language, ask a LLM for a suggestion and mark it as fuzzy.
- After editing `.po` files, recompile: `uv run python manage.py compilemessages`

See [`docs/localization.md`](docs/localization.md) for the full workflow.

---

## Submitting a pull request

1. Make sure `uv run ruff check .` and `uv run python manage.py check` both pass
2. Run `npm run test:js` if you touched any JavaScript
3. Push your branch and open a PR against `main`
4. Describe what the change does and why — link to the relevant Issue or Discussion
5. Tick the CLA box

The maintainer reviews PRs on a best-effort basis. Small, focused PRs are merged much faster than large ones.

**What happens to an accepted PR:** this repository is generated from a development repository for each release, so PRs are not merged with the button here. The maintainer applies your commits there with you as the author, credits you in the release notes, and closes the PR. Your change appears here with the next release.

---

## What's in scope

- Bug fixes
- Usability improvements to existing features
- Performance improvements
- Translations — see below for details
- Documentation fixes

## Translators wanted

gc-fox currently ships in English and German. Geocaching is a global hobby and we would genuinely love to support more languages. If you speak a language well enough to translate UI strings, your help is very welcome.

To add a new language:

1. Fill in the short [translation form](https://github.com/gc-fox/gc-fox/issues/new?template=translation.yml) — we'll create the language files for you, and if you like with an automatically translated first version, so you don't have to do everything from scratch
2. Translate the `msgstr` entries, or carefully review and improve them, for example with the free editor [Poedit](https://poedit.net), then open a PR or simply attach the files to your issue
3. You don't need to know Django or Python to contribute a translation — the `.po` format is plain text
4. It is ok to start with an automated translation, but before we officially add a language, we want a competent human for fine-tuning and error checking.

If you'd like to maintain a language long-term (keeping up with new strings as the app develops) please mention that in the form — it's more valuable than a one-off translation.

---

## What's out of scope (for now)

- Live Geocaching.com API integration — we currently don't have an API key
- Major new features without prior discussion — open an idea thread first so we can agree on approach

---

## Project layout

A quick map of the codebase:

| Path           | Contents                                                  |
|----------------|-----------------------------------------------------------|
| `geocaches/`   | Core app — models, views, services, importers, exporters  |
| `accounts/`    | User accounts and platform credentials                    |
| `preferences/` | Settings, reference points, export presets, log templates |
| `static/js/`   | Frontend JavaScript (HTMX + vanilla JS)                   |
| `templates/`   | Django templates                                          |
| `locale/`      | Translations                                              |

---

## Questions

Open a [Discussion](https://github.com/gc-fox/gc-fox/discussions) — it's the right place for anything that isn't a clear bug.
For anything that should not be public, write to [gc-fox@spazierenmitziel.online](mailto:gc-fox@spazierenmitziel.online).

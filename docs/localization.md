# Localization (i18n)

gc-fox ships with English source strings + German translations. This doc is the
single source of truth for everything translation-related: setup, daily
workflows, gotchas, and the pre-commit guard.

> **Always-known rules** (when to wrap strings, the JS escape gotcha) live in
> `CLAUDE.md` so an AI agent has them in ambient context. The workflows below
> are deeper and should be consulted on demand.

## Setup

- **Languages:** `en` (source), `de` (German). Configured in
  `gcfox/settings.py` (`LANGUAGES`, `LOCALE_PATHS`).
- **Catalog files:** `locale/<lang>/LC_MESSAGES/<domain>.po` (source) +
  `.mo` (compiled).
  - Domain `django` — strings extracted from Python + templates.
  - Domain `djangojs` — strings extracted from `static/js/*.js`.
- **Language switcher:** navbar dropdown in `templates/base.html` (posts to
  `set_language` at `/i18n/setlang/`).
- **JS catalog:** Django's `JavaScriptCatalog` view at `/jsi18n/`, loaded in
  `templates/base.html` before bootstrap so `gettext()` is available to every JS
  file.
- **gettext toolchain (Windows):** `mlocati.GetText` via winget — installed at
  `%LOCALAPPDATA%\Programs\gettext-iconv\bin\`. PowerShell
  sessions may need a PATH refresh after install.

### Why `django` and `djangojs`?

These domain names are a **Django convention**, not arbitrary:

- `django` is Django's default text domain for Python + templates. `gettext()`
  in Python and `{% trans %}` in templates look up strings in this domain.
- `djangojs` is the dedicated JS domain. `JavaScriptCatalog` serves only this
  domain; `makemessages -d djangojs` extracts only from `.js` files (using a
  different parser since JS syntax differs from Python).

The split exists for two reasons:

1. **Different parsers** — `xgettext --language=Python` vs.
   `--language=JavaScript`.
2. **Smaller JS catalog over the wire** — the browser downloads `/jsi18n/`;
   shipping every Python translation would bloat every page load.

You *can* define custom domains (`-d billing`, `-d emails`) for very large
codebases, but most projects stick with the two defaults.

## Wrapping user-facing strings

| Where | How |
|---|---|
| Templates | `{% load i18n %}` at top, then `{% trans "..." %}` or `{% blocktrans %}...{% endblocktrans %}` |
| Python — immediate eval (`messages.*`, `ValidationError`, runtime strings) | `from django.utils.translation import gettext as _` → `_("...")` |
| Python — lazy eval (model `verbose_name`, form labels, choice tuples, anything evaluated at import time) | `from django.utils.translation import gettext_lazy as _` |
| JS — plain | `gettext("...")` |
| JS — positional interpolation | `interpolate(gettext("... %s ..."), [v])` |
| JS — named interpolation | `interpolate(gettext("... %(name)s ..."), {name: v}, true)` |
| JS — plurals | `ngettext("one item", "%s items", n)` |

**Don't wrap:** log messages, `__str__` / `__repr__`, migrations, debug output,
GC/OC API field values, platform IDs (`gc`, `oc_de`), GPS device labels (come
from the device).

## Workflows

### A — update an existing translation (the 90% case)

No `makemessages` needed. Just:

1. Edit `msgstr` in `locale/de/LC_MESSAGES/django.po` (or `djangojs.po`).
2. If the entry is preceded by `#, fuzzy`, **remove that line** — `msgfmt`
   silently skips fuzzy entries (see [Gotchas](#gotchas)).
3. Recompile:
   ```powershell
   cd locale; uv run python ..\manage.py compilemessages -l en -l de; cd ..
   ```
4. **Restart the dev server.** Django caches catalogs at first use; the
   `runserver` auto-reload doesn't watch `.mo`.

### B — add a new wrapped string

1. Wrap the string per the table above.
2. Extract:
   - Templates / Python:
     ```powershell
     uv run python manage.py makemessages -l en -l de `
       --ignore=data --ignore=.venv --ignore=node_modules --ignore=static/vendor
     ```
   - JS: same command with `-d djangojs` added. Run both if both source kinds
     changed.
3. **Fuzzy-header gotcha for brand-new `.po` files:** if `makemessages` just
   *created* a file, its header has `#, fuzzy` and `Language: \n`. Remove the
   `#, fuzzy` line and set `Language: de` (or `en`) — otherwise `msgfmt`
   silently skips the whole catalog.
4. Fill the new German `msgstr` in `locale/de/LC_MESSAGES/<domain>.po`. Leave
   `en/<domain>.po` `msgstr` empty — gettext falls back to the `msgid` for the
   source language.
5. Compile + restart as in Workflow A.

### C — change a source string (msgid)

The source string itself is changing, not just its translation.

- **Tiny edit (typo, punctuation):** `makemessages` may flag the existing
  translation as `#, fuzzy` against the new msgid (using gettext's similarity
  matching, with the previous msgid shown on a `#| msgid` comment line). Review
  the pairing, fix `msgstr` if needed, **remove the `#, fuzzy` line**, compile.
- **Larger reword:** the old msgid becomes obsolete (`#~ msgid` line) and a new
  one appears with an empty `msgstr`. Translate the new one fresh; the obsolete
  one can stay (harmless) or be deleted.

## Fuzzy entries — the concept

A `.po` entry is **fuzzy** when gettext is uncertain whether the existing
translation still matches the source. It's a "this might be wrong, please
review" flag set by `msgmerge` (which `makemessages` invokes).

### How an entry becomes fuzzy

1. **Source string changed slightly.** Renaming `_("Delete cache")` to
   `_("Delete this cache")` — gettext sees the new msgid is ~80% similar to an
   old one and pairs them:
   ```
   #, fuzzy
   #| msgid "Delete cache"
   msgid "Delete this cache"
   msgstr "Cache löschen"
   ```
   The `#|` line shows the previous msgid so a human can decide whether the old
   translation still fits.
2. **Brand-new `.po` file header.** `makemessages` always stamps the header
   entry as `#, fuzzy` because placeholder fields (`Project-Id-Version:
   PACKAGE VERSION`, `Language: \n`) need filling in.
3. **Manually flagged** by a translation tool (Poedit, Lokalize).

### Why fuzzy matters: `msgfmt` silently skips them

When `compilemessages` builds the `.mo`, **`msgfmt` does not include fuzzy
entries in the compiled catalog.** No warning, no error. At runtime, gettext
doesn't find the msgid and falls back to it (English). Users see English while
the `.po` *looks* translated.

The header fuzzy is the same mechanism but worse: skipping the header drops
`Language: de` and other metadata, and some `msgfmt` versions then refuse to
compile the file at all.

### Resolving a fuzzy entry

Three valid actions:

1. **Translation still fits** → delete `#, fuzzy`, leave `msgstr` as-is.
2. **Translation needs an update** → fix `msgstr`, then delete `#, fuzzy`.
3. **Pairing was nonsense** → clear `msgstr` to `""`, delete `#, fuzzy`. The
   [pre-commit guard](#pre-commit-guard) will then catch it as untranslated.

After resolving: recompile and restart the dev server.

### Common false pairings to watch for

`msgmerge`'s similarity match is dumb enough to pair things you wouldn't:

- `"Tag"` ↔ `"Tags"`
- `"Found ✓"` ↔ `"Found"`
- Unrelated short msgids that happen to share prefixes

Always sweep `grep "fuzzy" locale/*/LC_MESSAGES/*.po` after `makemessages`.

## Gotchas

- **Block tags inside `{% blocktrans %}`** — Django 6 forbids `{% url %}` (and
  other block tags) inside `{% blocktrans %}`. Pre-resolve:
  ```django
  {% url 'foo' as foo_url %}
  {% blocktrans %}See <a href="{{ foo_url }}">…</a>{% endblocktrans %}
  ```
- **Escaped quotes inside `{% trans %}`** confuse `makemessages` — it truncates
  the msgid at the escaped quote, producing a malformed extracted string. Use
  the single-quote outer form:
  ```django
  {% trans 'X "Y" Z' %}   {# good #}
  {% trans "X \"Y\" Z" %} {# extraction breaks #}
  ```
- **`sort_header` templatetag** can't accept `{% trans %}` as an argument
  directly. Pre-resolve:
  ```django
  {% trans "Label" as col_label %}
  {% sort_header field col_label sort order %}
  ```
- **JS `\uXXXX` escapes inside `gettext()` are broken.** `makemessages` reads
  JS as text and extracts the escape as 6 literal characters (e.g. ` ` →
  `\`, `u`, `2`, `0`, `2`, `f`). At runtime JS evaluates it to 1 character. The
  catalog lookup mismatches and the translation never applies. Use the literal
  Unicode character or a plain ASCII alternative.
- **Locale-aware number formatting in `{{ value }}`** — see the dedicated
  section [below](#locale-aware-number-formatting-floats-in-templates). This
  is a recurring footgun whenever a Python `float` ends up in a `data-*`
  attribute, inline JSON, or `onclick` argument list.
- **Fuzzy entries are silently skipped by `msgfmt`** — see
  [Fuzzy entries](#fuzzy-entries--the-concept) above.
- **`compilemessages` walks the venv** when run from the project root (noisy
  but harmless — gettext can't compile `.py` files, so the venv pass is a
  no-op). Run from `locale/` to avoid the noise.
- **Always restart the dev server after `compilemessages`.** Django caches
  catalogs at first use; auto-reload doesn't watch `.mo`.

## Locale-aware number formatting (floats in templates)

This is the most damaging i18n bug class in the codebase because it's silent
in English, breaks the moment a German user touches the page, and the broken
output looks "almost right" (markers appear, just at wildly wrong positions).

### The mechanism

Django 6 always localizes numeric output in templates — `USE_L10N` was removed
as a togglable setting in Django 5.0. Whenever a request comes in with a
non-English locale, `{{ some_float }}` is rendered with the locale's decimal
separator.

| Locale | `{{ 48.123456 }}` renders as |
|---|---|
| `en` | `48.123456` |
| `de` | `48,123456` |

The German output is **valid German** but breaks any downstream parser that
expects machine-readable numbers.

### The three failure modes

**1. `data-*` attribute → JS `parseFloat()` truncation.**

```django
<div data-lat="{{ cache.latitude }}">   {# → data-lat="48,123456" in DE #}
```
```js
var lat = parseFloat(el.dataset.lat);   // → 48  (parseFloat stops at the ",")
```
The coordinate snaps to integer degrees. Map markers appear hundreds of km
from their actual location.

**2. Inline JSON literal in an attribute → invalid JSON.**

```django
data-map-state='{"lat":{{ map_state.lat }},"lon":{{ map_state.lon }},"zoom":{{ map_state.zoom }}}'
{# → data-map-state='{"lat":48,123456,"lon":...}' in DE — JSON parse error #}
```
The whole feature using that attribute silently fails to initialize because
`JSON.parse` throws.

**3. `onclick` argument list → wrong arity.**

```django
<button onclick="gcfZoomTo({{ min_lon }}, {{ min_lat }}, {{ max_lon }}, {{ max_lat }})">
{# → onclick="gcfZoomTo(8,123, 47,456, 9,123, 48,789)" in DE — JS parses 8 args #}
```
The function receives twice the expected number of arguments, the lat/lon
values are now integers, and the call does something nonsensical (or throws
if extra args trigger a type check downstream).

### The fix

Two equivalent approaches:

**A. `|unlocalize` filter** — best for one or two floats:

```django
{% load l10n %}
<div data-lat="{{ cache.latitude|unlocalize }}"
     data-lon="{{ cache.longitude|unlocalize }}">
```

**B. `{% localize off %}` block** — best when a whole region has multiple
floats (especially mixed with inline JSON / onclick calls):

```django
{% load l10n %}
{% localize off %}
<div id="cache-detail-config"
     data-cache-lat="{{ cache.latitude }}"
     data-cache-lon="{{ cache.longitude }}"
     data-map-state='{"lat":{{ map_state.lat }},"lon":{{ map_state.lon }}}'
     data-stages='[{% for s in stages %}{"lat":{{ s.latitude }},"lon":{{ s.longitude }}}{% endfor %}]'
     ...>
</div>
{% endlocalize %}
```

Both require `{% load l10n %}` at the top of the template.

### What's already safe

- **`{{ value|json_script:"id" }}`** — uses `DjangoJSONEncoder`, which emits
  locale-independent JSON. Cache list markers (`map_waypoints`,
  `coord_waypoints` in `detail.html`) flow through this and were unaffected
  by the original waypoint-position bug.
- **`{{ value|floatformat:N }}`** — produces locale-aware output by design.
  Fine for display text shown to the user, but **don't** use it when the
  output gets re-parsed by JS — use `|unlocalize` instead.
- **Integers** are not affected by `USE_L10N` alone. They'd only be
  reformatted with thousands separators if `USE_THOUSAND_SEPARATOR=True` (we
  leave it at the default `False`).

### When in doubt

Ask: "Will JS, the HTML parser, or any other machine read this number?" If
yes, `|unlocalize` it (or wrap with `{% localize off %}`). If it's purely
for human display, leave the localization on so German users see "1,5 km"
the way they expect.

## German house style

The German translation has consistent terminology and tone decisions, captured
in the AI's `feedback` / `project` memory:

- **Address form:** informal "du" (matches GC.com German UI and c:geo). Use
  imperative ("Wähle…", "Entsperre…") for direct instructions.
- **"Cache" / "Caches"** — anglicism, not "Geocache" or "Dose".
- **"Ignorierliste"** for "ignore list" (single compound, not "Ignore-Liste").
- **"für Importe gesperrt"** for "import-locked"; the inverse uses
  "Entsperre…" for the imperative.
- **"fusioniert" / "ent-fusioniert"** (hyphen on `ent-`) for "fused" /
  "de-fused" — the paired root is intentionally preserved over the more-natural
  "verschmolzen" / "aufgetrennt". The noun form is **"Ent-Fusionierung"**.
- **"Daten-Anreicherung"** for "Enrichment" (long but clearer than bare
  "Anreicherung").
- **"AL-Bewertungen"** for Adventure Lab reviews — matches the official ALC
  app's term.
- **"GC.com"** stays untranslated (proper noun). Platform IDs like `oc_de`
  also stay as-is.
- **Runtime error messages** (e.g. `_("GC.com: %(error)s")`) wrap only the
  prefix; the underlying exception text stays English since it comes from
  upstream APIs.
- **"Verbergen"** (noun) / **"verborgen"** (past participle) for hide-related
  terms — *not* "Ausblendung" / "ausgeblendet". Map-hide state labels use the
  compact form `"Verborgen (Sitzung)"` / `"Verborgen (dauerhaft)"`.
- **"in Warteschlange"** for "queued" (not "eingereiht").
- **German typographic quotes** `„…"` (U+201E + U+201C) preferred over single
  quotes or ASCII `"…"`. ASCII is an accepted fallback.

## Pre-commit guard

`scripts/check_i18n.py` enforces three invariants. It runs automatically via
`.githooks/pre-commit` when staged files (`templates/*.html`, `*.py`,
`static/js/*.js`, `locale/*.po`) could affect i18n.

| Check | Failure mode caught |
|---|---|
| **Extraction freshness** | Source has a wrapped string not yet in `.po` — runs `makemessages` and compares msgid sets |
| **Translation coverage** | An active German `msgstr` is empty — would fall back to English silently |
| **No fuzzy entries** | An active (non-obsolete) entry carries `#, fuzzy` — `msgfmt` would skip it |

### Running manually

```powershell
# Full check (~5s — runs makemessages)
uv run python scripts/check_i18n.py

# Fast check (skips makemessages, still runs translation + fuzzy checks)
uv run python scripts/check_i18n.py --skip-extract
```

The script always restores `.po` files to their committed state, even on
failure or interrupt (so a failed extraction-freshness check never leaves your
working tree dirty).

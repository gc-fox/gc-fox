<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/img/logo-dark.svg">
  <img src="site/img/logo-light.svg" alt="" height="90">
</picture>

# gc-fox

**Your geocaching workflow, sorted.**

gc-fox is an open-source geocache management tool — the spiritual successor to GSAK (Geocaching Swiss Army Knife), built with modern architecture. It runs locally on your machine as a desktop application.

> **Early beta.** This is a young project. Expect rough edges, missing features, and the occasional bug. Your feedback shapes what gets built next.

---

## What it does

- Import caches from **GPX / Pocket Queries**, **GSAK databases**, and **Adventure Lab exports**
- Filter, sort, tag, and manage your cache collection
- View caches on an interactive **map** with draw-to-filter support
- Enrich caches with **elevation** and **location** data
- Export to **GPX** or send caches straight to a **Garmin** GPS device (not yet tested with a real device)
- Plan **routes** and see the caches along the way; download **offline maps**
- **Dashboard** with calendar, statistics, D/T and Jasmer tables, and maps of your finds
- Manage **Adventure Labs** and **trackables** next to your caches
- Extend it with **Python plugins**: filters, tools, bulk actions, importers and exporters
- Supports both **Geocaching.com** (GC codes) and **Opencaching.de** (OC codes) caches

**Not yet included:** Geocaching.com live API (Opencaching API is supported), mobile app.

---

## Download

Head to the [Releases page](https://github.com/gc-fox/gc-fox/releases) and download the archive for your platform:

| Platform                   | File                   |
|----------------------------|------------------------|
| Windows (64-bit)           | `gc-fox-windows.zip`  |
| Linux (64-bit)             | `gc-fox-linux.tar.gz` |
| macOS (Apple Silicon)      | `gc-fox-macos.zip`    |

Extract the archive and run the `gc-fox` executable (`gc-fox.exe` on Windows). The app starts a local server and opens your browser automatically. Your data lives in `~/.gc-fox/`.

- **Windows:** if SmartScreen warns ("Windows protected your PC"), click **More info → Run anyway**.
- **macOS:** the app isn't Apple-signed yet, so macOS quarantines it. Open **Terminal**, `cd` into the extracted `gc-fox` folder, run `xattr -dr com.apple.quarantine .` once, then `./gc-fox`.

Full install instructions: [gc-fox.spazierenmitziel.online/docs/install.html](https://gc-fox.spazierenmitziel.online/docs/install.html)

---

## Getting started

1. **Extract and run** the app using the archive above
2. **Link your accounts** (optional) — for geocaching.com and Opencaching, see the [accounts guide](https://gc-fox.spazierenmitziel.online/docs/accounts.html). gc-fox is not an authorized geocaching.com application: please read the risks there before you allow access to the website
3. **Import your caches** — from a GPX/Pocket Query, a GSAK `.db3` file, or an Adventure Lab export
4. **Set a home location** — used for distance and bearing calculations
5. **Filter and explore** your collection in list or map view

See the [importing guide](https://gc-fox.spazierenmitziel.online/docs/importing.html) for step-by-step instructions.

---

## Feedback & community

This is an early release aimed at a small test group. Feedback is genuinely valuable at this stage — it directly influences what gets prioritised next.

| You want to ... | Go to |
|---|---|
| report a bug | [Bug report](https://github.com/gc-fox/gc-fox/issues/new?template=bug_report.yml) |
| ask how something works | [Questions](https://github.com/gc-fox/gc-fox/discussions/new?category=q-a) |
| suggest a feature | [Ideas](https://github.com/gc-fox/gc-fox/discussions/new?category=ideas) |
| give feedback, show your setup | [Discussions](https://github.com/gc-fox/gc-fox/discussions) |
| translate gc-fox | [Translators wanted](CONTRIBUTING.md#translators-wanted) |
| contribute code or documentation | [Contributing](CONTRIBUTING.md) |
| report a security problem | [Security](SECURITY.md), not public |

English and German are both fine. Posting needs a free GitHub account. If you don't have one, or prefer not to post publicly, write to [gc-fox@spazierenmitziel.online](mailto:gc-fox@spazierenmitziel.online).

---

## License

Licensed under the [Apache License 2.0](LICENSE).

Contributions are welcome. Before your first pull request is merged, you will be asked to agree to the [Contributor License Agreement](CLA.md) — a short statement that you grant the maintainer the right to use your contribution.

---

## Building from source

Requires Python 3.14+ and [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/gc-fox/gc-fox.git
cd gc-fox
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Then open `http://127.0.0.1:8000` in your browser.

---

## Map data and credits

Map data &copy; [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL). Base maps and overlays are provided by [OpenFreeMap](https://openfreemap.org), [OpenTopoMap](https://opentopomap.org) (CC-BY-SA), Esri World Imagery, [ÖPNVKarte by memomaps.de](https://memomaps.de) (CC-BY-SA) and [OpenRailwayMap](https://www.openrailwaymap.org) (CC-BY-SA). Attributions are also shown on the maps themselves and on the app's About page.

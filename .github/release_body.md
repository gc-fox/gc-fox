### Download

| Your system | Normal use | For finding problems |
|---|---|---|
| **Windows** | [Download](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-windows.zip) | [Debug build](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-windows-debug.zip) |
| **macOS (Apple Silicon)** | [Download](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-macos.zip) | [Debug build](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-macos-debug.zip) |
| **Linux** | [Download](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-linux.tar.gz) | [Debug build](https://github.com/gc-fox/gc-fox/releases/download/{tag}/gc-fox-linux-debug.tar.gz) |

The same files are listed at the bottom of this page under **Assets**. If you only see the word "Assets", click it to open the list. You don't need the "Source code" files there.

**Not sure? Take the one for normal use.** The debug build shows a detailed error page in your browser when something breaks, which you can copy into a bug report. In the normal build, the details are written to `~/.gc-fox/logs/gc-fox.log` instead.

Both builds keep their data in the same place (`~/.gc-fox/`), so you can switch between them freely.

### Install
- **Windows:** extract the zip, run `gc-fox.exe`. If SmartScreen warns ("Windows protected your PC"), click **More info → Run anyway**.
- **Linux:** extract the tar.gz, run `./gc-fox`
- **macOS:** extract the zip, then in **Terminal** `cd` into the extracted `gc-fox` folder and run `xattr -dr com.apple.quarantine .` once, then `./gc-fox`.

The app starts a local server and opens your browser automatically.
Your data is stored in `~/.gc-fox/`.

> **macOS note:** the app is not yet Apple-signed, so macOS quarantines it. Without the `xattr` step above you'll get repeated "unidentified developer" warnings — one per bundled library (e.g. `_struct.cpython-314-darwin.so`). The `xattr -dr` command clears them all at once; you only need it the first time after downloading.

### Feedback
- **Something is broken?** [Report a bug](https://github.com/gc-fox/gc-fox/issues/new?template=bug_report.yml)
- **Questions, ideas, feedback?** [Discussions](https://github.com/gc-fox/gc-fox/discussions)
- **Your language is missing?** [Translators wanted](https://github.com/gc-fox/gc-fox/blob/main/CONTRIBUTING.md#translators-wanted)

English and German are both fine. If you think a term is wrong or could be improved in English or German, please tell us with the [translation form](https://github.com/gc-fox/gc-fox/issues/new?template=translation.yml).

# How it works

## Files READ (allowlist; nothing else is ever opened)

| Platform | File | Why |
|---|---|---|
| Windows | `<ProgramData>\Epic\EpicGamesLauncher\Data\Manifests\*.item` | JSON per installed game: `AppName`, `DisplayName`, `InstallLocation`, `ManifestLocation`, `StagingLocation`, `InstallationGuid`, `InstallSize`, optional `CompleteManifestPath` / `PendingManifestPath` |
| Windows | `<ProgramData>\Epic\UnrealEngineLauncher\LauncherInstalled.dat` | JSON `InstallationList[]` with `InstallLocation`, `AppName` |
| Linux | `<heroic config>/legendaryConfig/legendary/installed.json` (also `$XDG_CONFIG_HOME/heroic`, the Flatpak path, or `--heroic-config`) | dict `app_name -> {install_path, title, install_size, egl_guid, ...}` |
| both | `backups/<ts>/manifest.json`, `quarantine/<ts>/quarantine.json` | the tool's own journals |
| both | backup copies of record files (`restore`) | only when the original name is allowlisted and SHA-256 matches |

Everything else (folder sizes, log ages, the *names* of `.egstore/*.manifest` files, wine prefix sizes) comes from directory listings and `stat()` only; contents are not opened. Names such as `user.json`, `GameUserSettings.ini`, `*token*`, `*auth*`, `*cookie*`, `config.json` are explicitly denied.

## Files WRITTEN (only with `--apply`)

- `repair --apply`: the same record files, path fields only: `.item` -> `InstallLocation`, `ManifestLocation`, `StagingLocation`, `CompleteManifestPath`, `PendingManifestPath` (when present and under the old install folder); `LauncherInstalled.dat` -> `InstallLocation`; `installed.json` -> `install_path`. First, `~/.epic-disk-doctor/backups/<UTC>/` receives a copy of **every** record file plus `manifest.json`.
- `restore --apply`: writes the backup bytes back to the original record files.
- `clean --apply` / `quarantine restore`: moves folders/files (see below) and writes `quarantine.json`.

Edits splice the new string into the original text, so BOM, line endings (CRLF/LF), key order and whitespace stay byte-identical. Writes go to a temp file in the same folder, are fsynced and swapped in with `os.replace`. After each edit the result is parsed again and compared with the expectation.

## Detection

1. Read all records. A record is *broken* when `InstallLocation` / `install_path` is not a directory.
2. Roots searched (2 levels deep, listing only): `--library-root` paths, default roots (real Windows drives: `X:\Epic Games`, `X:\Program Files\Epic Games`, `X:\Games`, ...; Linux: `~/Games`, `~/Games/Heroic`, `/mnt/*/Games`, `/run/media/*/*/Games`, ...) and parent folders of games that exist.
3. A game folder contains `.egstore`. If a broken record's guid equals `<guid>.manifest` in exactly one folder: **moved**. Zero: **missing**. Several: **missing (ambiguous)**, never auto-repaired.
4. **Orphan**: a game folder in a root that no record points to, contains or lies inside of, and whose guid matches no record.
5. **Caches**: Windows `%LOCALAPPDATA%\EpicGamesLauncher\Saved\webcache*`, `Logs`, `Crashes`; per game `.egstore\bps`. Heroic: logs older than 30 days, `Cache`, `Code Cache`, `GPUCache`, `DawnCache`, `GrShaderCache`, `ShaderCache`, `~/.cache/heroic`, `.egstore/bps`. Wine prefixes are `info` only and can never be cleaned.

The size walker is iterative, never follows symlinks/junctions, and skips what it cannot read. GB means GiB (1024^3).

## Quarantine

`clean --apply` renames (same drive) or copies-then-removes via `shutil.move` (different drives) each selected item into `~/.epic-disk-doctor/quarantine/<UTC>/NNN_name` (or `--quarantine PATH`) and records it in `quarantine.json` (id, original path, size, status). `quarantine restore <id|all>` moves items back and refuses when the original path exists. There is intentionally no purge command.

`--only caches` (default) / `orphans` / `all`: orphans are moved only with `--only orphans`; with `all` they appear in the dry run and are refused on apply. Orphans are never moved while the launcher runs, even with `--force`.

## Launcher-running check

Windows: `tasklist /FI "IMAGENAME eq EpicGamesLauncher.exe"`. Linux: `pgrep -i -x heroic`. If the check tool is unavailable the launcher is assumed not running, so close it yourself.

## Exit codes

0 ok · 1 error / partial failure · 2 refused.

## GUI (`epic-disk-doctor gui`)

`epic_disk_doctor/gui.py` is a tkinter Canvas window (dark palette from `ui_model.py`: bg `#0f1220`, card `#181c30`, accent `#7c5cff`, accent2 `#22d3ee`). `tkinter` is imported lazily, so the CLI works without it; with no tkinter or no display the command prints a bilingual hint and exits 1. The GUI calls the same scan/repair/clean/restore functions as the CLI, runs scans in a background thread, and starts with **dry-run ON**: actions show a preview dialog and change nothing until you switch to "Apply for real" and confirm. It has no network code. It has **not yet been verified on a real display, on Windows or with Heroic**.

If `assets/icon.png` exists and Tk can load it, it is set as the window icon (any error is ignored).

## Assets (`assets/`, `tools/`)

| File | What | Produced by |
|---|---|---|
| `assets/logo.svg`, `assets/logo-wordmark.svg` | Original logo (controller/disk with a medical cross, violet-to-cyan gradient). Not Epic's logo. | hand-written SVG |
| `assets/icon.png` | 256x256 RGBA window icon | `python3 tools/make_assets.py` (stdlib `zlib`/`struct`; deterministic) |
| `assets/mockup-summary.svg`, `mockup-games.svg`, `mockup-clean.svg` | Illustrations of the dark UI with made-up sample data. **Not screenshots**; each carries a footer saying so. | `python3 tools/make_mockups.py` (stdlib; deterministic) |

Both scripts accept an optional output path/directory argument. `tests/test_assets.py` checks that the assets exist, the SVGs parse as XML and the PNG header is valid.

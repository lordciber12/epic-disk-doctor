# Security policy

Epic Disk Doctor edits launcher record files and moves folders, so safety is the main feature.

## Design guarantees (checked by tests where noted)

- Standard library only; no network code, no telemetry (a test checks imports).
- Never deletes user data: no `os.remove`/`rmtree`/`unlink` calls except cleanup of its own temp file (test).
- Reads only allowlisted record files (`*.item`, `LauncherInstalled.dat`, `installed.json`) plus its own backup/journal files; credential-like names are denied (a test spies on every `open`).
- Dry-run by default; backups before any write; atomic writes; quarantine restore never overwrites.
- Refuses while the launcher is running unless `--force` (orphans: never).

## What it writes

`~/.epic-disk-doctor/` (or `--state-dir`): `backups/`, `quarantine/`. And, only with `--apply`, the record files listed in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private "Report a vulnerability" feature (Security tab) on this repository, or contact the maintainer, Anthony Atencio (Elementx Corporation), via the GitHub profile. Include version, OS and reproduction steps, **without** attaching credentials, tokens or personal data. Supported: the latest release.

## Known limits

Not yet verified against real launcher installs; keep your own backups of important saves. Not affiliated with Epic Games, Inc.

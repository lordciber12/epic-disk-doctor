# Contributing

Ground rules:

- Pure Python 3.8+, **standard library only**. No network, no telemetry, no new dependencies.
- Original code only; do not paste code from other tools.
- Every source file starts with `# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT` (a test checks).
- Never add code that deletes user data (`os.remove`, `shutil.rmtree`, `unlink`...) or opens files outside the allowlist in `epic_disk_doctor/core.py`; tests grep for both.
- Every user-facing message goes through `epic_disk_doctor/i18n.py` with both `es` and `en` entries.
- Never commit real launcher files, tokens or personal paths. Test data must be invented (see `tests/fakes.py`).

## Running tests

```
python -m unittest discover -s tests
```

Tests build fake Windows and Heroic layouts in temp dirs, so they run on any OS. Add a test for every behaviour change. If you can verify against a real Windows launcher or Heroic, please report what you saw (without credentials) in an issue.

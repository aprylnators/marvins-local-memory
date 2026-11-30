# Changelog

All notable changes to **Marvin's Local Memory Plugin** are documented in this file.

## [Unreleased]

### Fixed
- **Windows: Eliminated phantom terminal window flashes during background memory consolidation.** Added `CREATE_NO_WINDOW` (`0x08000000`) to `subprocess.run()` calls in `scripts/dream_engine.py` so background distillation runs completely silently without flashing a console window on Windows desktops.
- **Upgrade note:** If you already had the background memory service running before updating, restart the background daemon (or reboot) once so the updated `dream_engine.py` loads into memory.

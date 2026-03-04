# Changelog

## [1.4.1] — 2026-03-04

### Fixed
- **Cross-Format Conversion Bug**: Fixed a critical issue where FFmpeg would crash when converting to formats other than MP4 (like MKV or AVI) due to an incompatible `-movflags +faststart` flag being mistakenly applied to all outputs.

### Changed
- **Premium App Icon**: Added a beautiful, AI-generated custom liquid-glass icon to the application window, taskbar, and the desktop launcher.
- **Silent Launcher**: Updated `run.bat` to create a completely silent `Video Converter` shortcut on the desktop. The app now opens instantly with zero console windows flash, offering a professional native-app experience.
## [1.5.0] — 2026-02-23

### Added
- **`README.md`** explaining the motivation (free alternative to paywalled online converters), features, and quick start
- **Dual real-time progress bars**
  - **Global bar** — teal bar + "File X of N" label that smoothly advances across the whole batch
  - **Per-file bar** — cyan bar showing 0→100% for the current file, driven by FFmpeg's `-progress pipe:1` output
  - **Live ETA** — "~42s left" / "~2m 15s left" counter, derived from `out_time_us=` and `speed=` fields
  - Bars reset cleanly 4s after all conversions finish
- `_probe_duration()` helper: ffprobe reads total duration before each file starts
- `_ffprobe_path()`: unified helper for finding ffprobe (bundled → PATH → sibling of ffmpeg)
- Stderr drained in background thread during conversion to prevent pipe-buffer stall

## [1.4.1] — 2026-02-23

### Fixed
- **Convert All button broken** — `FFMPEG_DIR` was pointing to `app/ffmpeg_bin/` but FFmpeg lives at the project root `ffmpeg_bin/`. Fixed by setting `PROJ_ROOT = HERE.parent` and resolving `FFMPEG_DIR`, `OUTPUT_DIR` relative to root. Added fallback path search for backward compatibility.
- `run.bat` moved to `app/` with root-relative paths (`%ROOT%\..`) for `.venv` and shortcut creation
- Root folder is now clean: only `LICENSE`, `Video Converter.lnk`, `.venv/`, `app/`, `ffmpeg_bin/`

## [1.4.0] — 2026-02-23

### Added
- **Multi-format conversion** — accepts any common video format as input (MKV, MP4, AVI, MOV, WebM, FLV, TS, M4V, WMV, MTS, M2TS, 3GP, OGV, VOB, DIVX)
- **Output format selector** — dropdown in the action bar to choose target format (MP4, MKV, AVI, MOV, WebM, FLV, TS, M4V); files already in the chosen format are skipped automatically with a warning
- **Per-container codec profiles** — each output format has smart codec defaults:
  - MKV → stream copy everything (accepts all codecs)
  - MP4/MOV/M4V → copy AAC/MP3/AC3; transcode others to AAC 192k
  - AVI → copy MP3/AC3; transcode others to libmp3lame 192k
  - WebM → re-encodes video to VP9 + audio to Opus 128k
  - FLV/TS → copy AAC/MP3; transcode others to AAC 192k
- **Format badge** on each file row showing the input format
- **`app/` subfolder layout** — all source files live in `app/`; root contains only `run.bat`, `LICENSE`, and `Video Converter.lnk`
- **MIT `LICENSE`** file at project root (ready for GitHub)

### Fixed
- **Windows taskbar icon** — `ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID()` set before Tkinter init; this correctly overrides the default Python taskbar icon
- `Video Converter.lnk` shortcut now created at the root with the custom `app_icon.ico`

### Changed
- App title changed to "Video Converter" (was "MKV → MP4 Converter")
- Placeholder updated to list all supported input formats
- `run.bat` now references `app\converter.py` and `app\requirements.txt`

---

## [1.3.0] — 2026-02-23

### Added
- Inline FFmpeg install (no popup dialog)
- `converted/` output folder for all MP4 output
- "📂 View Files" button in header
- Per-row "📁" button after successful conversion

---

## [1.2.1] — 2026-02-23

### Fixed
- Opus/Vorbis audio transcoded to AAC for MP4 compatibility

---

## [1.2.0] — 2026-02-23

### Added
- Custom app icon (`app_icon.ico`)
- FFmpeg auto-locate (bundled + PATH)
- Console hidden via `pythonw.exe`

---

## [1.1.0] — 2026-02-23

### Changed
- Full color palette overhaul: purple/blue → green/cyan/teal
- Enhanced Liquid Glass UI

---

## [1.0.0] — 2026-02-23

### Added
- Initial release of MKV → MP4 Converter

# Changelog

All notable changes to this project. Versions refer to the two components:
**plugin** (live trainer) and **editor** (save editor).

## [1.5.1] — 2026-12-11 (build + docs hotfix)

No behaviour change in either binary (plugin still reports `v1.5`, editor `v5.1`);
this release fixes cross-machine builds and documents every known situation.

### Build scripts

* `src/save-editor/build.ps1`: Python probing now actually creates a Tk root
  (`Tk() → withdraw → update → destroy`) instead of only `import tkinter`. A
  Python that imports tkinter but has broken Tcl/Tk data is now rejected with
  `This Python's tkinter is broken…` instead of producing a windowless exe.
* Both build scripts: `pip`, `PyInstaller` and `csc` are invoked with
  `$ErrorActionPreference` temporarily set to `Continue`, so stderr output is no
  longer turned into a fatal `NativeCommandError` on Windows PowerShell 5.1.
  Return codes are captured explicitly (`$pyiRc`, `$cscRc`).
* Renamed `$args` → `$pyiArgs` / `$cscArgs` (no longer shadows the automatic
  variable). Verified: PS 5.1 and PS 7 both compile the plugin (57,856 B) and
  build the editor (18.8 MB); `--check` still 10/10.

### Docs

* New `docs/FAQ.md` / `docs/FAQ.zh-CN.md`: 70+ situations across download,
  build, install, plugin runtime, editor runtime, save safety, new machine,
  compatibility, uninstall and bug-report contents — each with symptom, cause
  and fix, quoting the real log/error strings.
* `docs/USAGE.md` / `docs/USAGE.zh-CN.md`: pre-flight checklist and a
  17-row troubleshooting quick table linking into the FAQ.
* README (both languages) links the FAQ; build requirements note PS 5.1 support.

## [1.5 / 5.1] — 2026-12-11

First public, source-only release.

### Plugin 1.5

* Runtime scan of 64 variable groups / 1926 variables on 1.8B.
* One-key everything (money, unlocks, quests, routes), money-only, unlock-only.
* Character task board: 45 characters, per-branch success/failure, solo/shared
  route toggles, one-key all-solo / all-shared.
* Startup consistency check for all 168 character branch entries.
* Characters without a dedicated route flag are greyed out instead of silently
  doing nothing.
* Write failures surface a toast; success toasts report the real write count.
* Undo of the previous one-click action; values re-read after every write.
* Configurable hotkeys (F8/F7/F9/F10), auto-open, click blocking, start page.
* Graceful no-artwork mode: "立绘资源没打包进来（portraits.dat）" + letter
  placeholders.

### Editor 5.1

* Per-branch quest editing grouped by character, with portraits and bilingual
  names.
* One-key presets for route policy, money, unlocks, gallery, achievements.
* 20-point save health check and one-key repair (money overflow, day mismatch,
  solo+shared and success+failure conflicts).
* Money clamp 0..9,999,999 to stop 32-bit overflow turning cash negative.
* Automatic timestamped backup before every write; byte-identical restore
  verified by the self-test.
* `--check` self-test: 10 read/write round-trips, exits with a log file.
* Three background themes (day/night/tech), 中/双/英 language modes, all saved.
* Gallery unlock from `gallery_keys.gz`, with game-folder fallback.

### Repository

* Source-only layout, no game files or artwork; `.gitignore` blocks them.
* `build.ps1` for both components with pre-flight validation and clear errors.
* Artwork and data-table builders (`tools/`), local CI guard for table drift
  (`tools/ci.ps1`).
* English and Chinese documentation.

## Earlier internal iterations

* Fixed save-time money bugs and story-flag corruption caused by writing
  inconsistent variable types.
* Made every quest branch individually writable instead of only whole characters.
* Switched the plugin from "apply at game start" to live in-game writes.
* Added runtime re-read verification after each write.

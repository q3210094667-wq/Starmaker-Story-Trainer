# Starmaker Story Trainer

An all-in-one trainer for **Starmaker Story 1.8B** (single-player), in two pieces
that share the same data tables:

| Component | Runs | What it does |
|---|---|---|
| **Live plugin** (`src/live-plugin`) | inside the game, via BepInEx 5 | edits money, followers, unlocks, quest branches and character routes **while the game is running** |
| **Save editor** (`src/save-editor`) | standalone Windows app (one .exe) | edits every save field offline, per-branch quest control, repair tools, gallery/achievement unlock |

Both have a Chinese/English UI switch, and both degrade gracefully when the
optional artwork bundle is missing (letter/`?` placeholders instead of
portraits, solid-colour backgrounds instead of photos).

> This repository ships **no game assets and no game files**. It is source code
> plus a build script. See [NOTICE.md](NOTICE.md).

## Features

**Live plugin**

* Connects to 64 GameCreator variable groups / 1926 variables at runtime.
* One-key "everything": money, followers, income, unlocks, quests, routes, gallery.
* Per-character task board: success / failure per branch, solo / shared route toggle.
* One-key "all solo" and "all shared" route presets.
* 45 characters with portrait + Chinese/English names.
* Jump-to-character search, per-branch expansion, undo, on-screen toast feedback.
* Hotkeys: `F8` panel, `F7` everything, `F9` money, `F10` unlocks (configurable).

**Save editor**

* Auto-detects the save folder and all slots, parses 1400+ variables per save.
* One-key presets (solo/shared, money, unlock, clear progress, achievements).
* Task board grouped by character, every branch switchable success/failure.
* Full variable browser with search, Chinese annotations for English keys.
* Save health check + one-key repair (money overflow, day/cash mismatch,
  solo+shared conflicts, success+failure conflicts).
* Built-in self-test: `--check` runs 10 read/write round-trip tests.
* Three background themes (day / night / tech), configurable, remembered.

## Quick start

### 1. Live plugin (in-game, real-time)

```powershell
# prerequisites: the game, BepInEx 5.4.x (x64, Mono), .NET Framework 4.x
git clone https://github.com/q3210094667-wq/Starmaker-Story-Trainer.git
cd Starmaker-Story-Trainer
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Install
```

Without an artwork bundle the plugin builds in ~2 s and shows initial-letter
placeholders. To embed portraits rebuilt from your own copy:

```powershell
python tools\build_assets.py --assets "D:\my-extracted-art" --out data
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Portraits data\portraits.dat -Install
```

### 2. Save editor (standalone .exe)

```powershell
py -3 -m pip install -r src\save-editor\requirements.txt -r src\save-editor\requirements-build.txt
.\src\save-editor\build.ps1
# -> dist\StarmakerSaveEditor.exe   (single file, no Python needed on the target PC)
```

Or run from source: `python src\save-editor\starmaker_save_editor.py`

Verify a build without touching your saves:

```powershell
.\dist\StarmakerSaveEditor.exe --check   # writes check.log, expect "合计 10/10 通过"
```

## Requirements

* Windows 10/11 x64, **Starmaker Story 1.8B** installed.
* Live plugin: BepInEx **5.4.x** (x64, Mono). BepInEx 6 / IL2CPP will not load it.
* Building the plugin: Visual Studio 2022 Build Tools (Roslyn `csc`) or any
  Roslyn compiler; no .NET SDK required.
* Building the save editor: Python 3.9–3.13 with **tkinter** (official
  python.org installer), Pillow, PyInstaller.
* Running the built .exe: nothing (self-contained).

## Repository layout

```
src/live-plugin/     LiveTrainer.cs, Data.g.cs (generated), build.ps1
src/save-editor/     starmaker_save_editor.py, requirements*.txt, build.ps1
tools/               build_assets.py, gen_char_data.py, dump_chars.py, ci.ps1
data/                gallery_keys.gz (key names only)
docs/                install / usage / development / troubleshooting (EN + 中文)
```

## Documentation

* [docs/INSTALL.md](docs/INSTALL.md) — step-by-step install (EN) ·
  [中文](docs/INSTALL.zh-CN.md)
* [docs/USAGE.md](docs/USAGE.md) — every panel and hotkey (EN) ·
  [中文](docs/USAGE.zh-CN.md)
* [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — architecture, data tables, tests
* [docs/FAQ.md](docs/FAQ.md) — **all known situations and fixes** (download, build,
  install, runtime, saves, new machine, uninstall; 70+ entries) ·
  [中文](docs/FAQ.zh-CN.md)
* [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — panel missing, "not
  connected", DPI scaling, tkinter, placeholders (EN) ·
  [中文](docs/TROUBLESHOOTING.zh-CN.md)

## Compatibility and safety

* Saves are **backed up automatically** before the editor writes (byte-identical
  restore verified by the self-test).
* Money values are clamped to a safe range so the game's int fields never
  overflow into negatives.
* Route conflicts (solo + shared, success + failure) are detected and repaired.
* The plugin writes through the game's own `GlobalNameVariablesManager`, so the
  game sees the change immediately, without reloading the save.
* Offline single-player only. Do not use with cloud sync running mid-write.

## License

MIT for the code. Game assets remain with their owners — see
[LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

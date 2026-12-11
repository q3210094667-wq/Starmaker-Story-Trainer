# NOTICE

## What this repository contains

Source code only:

* `src/live-plugin/` — a BepInEx 5 plugin written in C# (runs inside the game).
* `src/save-editor/` — a Python/tkinter save editor (builds into one .exe).
* `tools/` — reproducible data/asset builders.
* `data/gallery_keys.gz` — a plain list of **save-file key names** (e.g.
  `Scene_Seen_gabrielshoot1`) used to unlock the in-game gallery. It contains
  identifiers only: no images, no text, no audio, no executable code from the
  game. It is generated from the user's own save data and is required for the
  gallery unlock feature to work.

## What this repository does NOT contain

No part of the game. Intentionally excluded and git-ignored:

* `Starmaker Story.exe`, `Starmaker Story_Data/`, `BepInEx/`, `doorstop_config.ini`,
  `winhttp.dll`
* extracted artwork: `portraits.dat`, `portraits.json`, `ui_assets.zip`,
  `assets/bg_*.jpg`
* save files (`NANOSAVE_*`), game logs, decompiled game assemblies
* prebuilt binaries (`*.dll`, `*.exe`)

Users who own the game can rebuild the artwork bundles from their own copy with
`tools/build_assets.py` (see `docs/INSTALL.md`). Those bundles are for personal
use and must not be redistributed.

## Trademarks

"Starmaker Story" and all related names, characters and artwork are the property
of their respective rights holders. This project is an unofficial, fan-made
utility, not affiliated with or endorsed by the game's developer or publisher.

## Third-party components

* BepInEx 5 — LGPL-2.1 (not bundled; the user installs it separately).
* HarmonyX / MonoMod — shipped as part of BepInEx (not bundled here).
* Pillow — HPND license (Python dependency, installed via pip / bundled by
  PyInstaller into the user's own build).
* PyInstaller — GPL-2.0 with a bootloader exception (build tool only).

## Responsible use

Single-player, offline use only. Back up your saves before writing. The authors
are not responsible for corrupted saves, lost progress or account issues caused
by misuse.

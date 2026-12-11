# Troubleshooting

Logs first:

* plugin — `<game>\live_trainer.log`, `<game>\BepInEx\LogOutput.log`
* editor — `check.log` next to the exe (`--check`), plus dialogs in the UI

> This page explains *why* and *how to diagnose*. For the **stage-by-stage list of
> every known situation** (download, build, install, runtime, saves, new machine,
> uninstall; 70+ entries) see [FAQ.md](FAQ.md).

## Plugin

### The panel never appears

1. `live_trainer.log` exists? If not, BepInEx did not load the plugin.
   Check `BepInEx\LogOutput.log` for `StarmakerLiveTrainer` and any
   `FileLoadException` / `TypeLoadException`.
2. BepInEx **5.x Mono x64**? BepInEx 6 / IL2CPP builds ignore this DLL silently.
3. `BepInEx\plugins\StarmakerLiveTrainer.dll` present and non-zero?
4. Press `F8` — the panel may be off. `启动页` config is irrelevant if the panel
   is closed.
5. Full-screen exclusive mode can hide IMGUI overlays; run borderless/windowed.

### `未连接` / `已连接 0 组`

The plugin loaded but could not find `GlobalNameVariablesManager`. Causes:

* Game version differs from 1.8B and the type moved.
* The panel opened before the game finished loading. Wait for the main menu, then
  press 重连 in the panel (or restart).
* Another mod replaced the variables manager.

### Text/buttons look huge or tiny

The plugin scales with `Screen.dpi / 96`. At 200% Windows scaling that is 2.0.
If your setup reports an odd DPI, set the game to a fixed resolution and restart.
The panel clamps the scale to a sane range and logs `推断缩放=` at startup.

### Clicks do nothing / click goes through to the game

`打开面板时屏蔽游戏点击 = true` blocks click-through. If the game still reacts,
the window lost focus — click the game once, then `F8`.

### Values change but the game UI does not

Some HUD elements cache their text. Open a menu / change scene to force a
refresh. The underlying variable is already updated (check the variables page
after the refresh).

## Save editor

### Double-click does nothing

* Antivirus quarantined the unsigned PyInstaller exe. Add an exclusion.
* Built with a Python whose tkinter was broken → no window. Rebuild with the
  official python.org interpreter; the build script refuses that case, but an
  old exe may predate the check.
* Run it from a console to see the error:
  `.\StarmakerSaveEditor.exe` (windowed builds show errors in a dialog).

### “未找到存档”

Default path: `%USERPROFILE%\AppData\LocalLow\Arvus Games\Starmaker Story\Saves`.
If you use a portable/cracked install with a different LocalLow, set the folder
manually; it is stored in `%APPDATA%\StarmakerTrainer\config.json`.

### Portraits show as `?` / letters

The artwork bundle is not embedded. That is expected for a clean clone — see
`tools/build_assets.py`. Everything else (money, quests, routes, gallery) works.

### Gallery unlock does little

`data/gallery_keys.gz` missing or unreadable. The editor falls back to the game
folder, which may not exist on your install. Rebuild the exe with `--add-data`
(handled automatically by `build.ps1` when `data/gallery_keys.gz` exists).

### “写入失败” / save rejected

* Game running and holding the file: close it, or let the editor's auto-write
  retry.
* Read-only attribute or cloud-sync lock (OneDrive): unpause sync.
* The editor always backs up first; restore with 保险箱 → 还原选中备份.

### Money became negative / huge

Only possible if something bypassed the clamp (hand-edited save). Open 存档体检
and run 一键修复, or set money with the preset (max 9,999,999).

## Both

### After a game update

Variable names can change. Check `<game>\vars_dump.tsv` (written by the plugin)
and the variables page; if a group vanished, the data tables need an update
(`tools/gen_char_data.py`, `src/live-plugin/Data.g.cs`).

### Where are my backups?

* Editor: `<save folder>\_一键修改器备份\` and `*.bak_*` next to `SAVE.GZ`.
* Plugin: no file backups; it snapshots values in memory for 撤销.

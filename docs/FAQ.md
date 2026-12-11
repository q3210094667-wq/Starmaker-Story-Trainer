# All Known Situations and Fixes

This page walks the full chain — **download → build → install → run → saves → new
machine → uninstall** — and lists **every failure mode currently known**. Each entry
gives: symptom, cause, fix.

> Anything not listed here: start with [section 0](#0-do-these-three-things-first) to
> collect logs, then pick the closest section. Do not reinstall the game first.

## 0. Do these three things first

1. **Read the logs**
   - Plugin: `<game dir>\live_trainer.log`, `<game dir>\BepInEx\LogOutput.log`
   - Editor: `check.log` next to the exe (written by `--check`); status bar at the bottom
2. **Back up first**: the editor backs up on every write; manual snapshot is
   保险箱/Time Machine → “Back up now”.
3. **Confirm versions**: game **1.8B**, BepInEx **5.4.x x64 Mono**, plugin title
   `v1.5`, editor title `v5.1`.

---

## A. Download and unpack

### A1. `git clone` is slow or fails

**Symptom**: hangs, `RPC failed`, `early EOF`. **Cause**: GitHub connectivity.
**Fix**: use `Code → Download ZIP`; or `git clone --depth 1 <url>`; set
`git config --global http.proxy` behind a corporate proxy.

### A2. Missing files after unzip (`tools`, `docs`)

**Cause**: antivirus removed `.ps1`/`.py`, or the archive was not fully extracted.
**Fix**: restore from quarantine, re-extract, expect ~29 tracked files. The repo
intentionally ships no exe/dll — that is not a missing file.

### A3. Mojibake in Chinese docs

**Cause**: a legacy editor opening UTF-8 as ANSI.
**Fix**: use VS Code / Notepad++ / Windows 11 Notepad.

### A4. Path too long during unzip or build

**Fix**: move the repo to a short path such as `D:\Trainer`, or enable long paths.

### A5. No exe/dll in the repo or Release

**Cause**: by design — source only, no game assets, no unsigned binaries.
**Fix**: build per [INSTALL.md](INSTALL.md); one command:
`.\build-all.ps1 -GameDir "your game dir"`.

---

## B. Build environment

### B1. `running scripts is disabled on this system`

**Fix**: per-run bypass:
`powershell -NoProfile -ExecutionPolicy Bypass -File .\build-all.ps1 -GameDir "D:\Games\PC"`,
or `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. Files from a ZIP may also be
marked as coming from the internet: `Unblock-File .\src\live-plugin\build.ps1`.

### B2. Double-clicking `.ps1` opens Notepad

**Fix**: run it inside PowerShell, or right-click → Run with PowerShell.

### B3. `Roslyn csc.exe not found`

**Cause**: no VS2022 Build Tools with “.NET desktop build tools”.
**Fix**: install them, or pass `-Csc "path\csc.exe"`. No .NET SDK required.

### B4. `Missing assembly: ...GameCreator.Runtime.Core.dll`

**Cause**: wrong `-GameDir`, or not 1.8B.
**Fix**: point at the folder containing `Starmaker Story.exe`, not `_Data`.

### B5. `BepInEx not found under ...`

**Fix**: extract BepInEx 5.4.x x64 into the game root and launch once to generate
`BepInEx\core`.

### B6. Game path with spaces, Chinese characters, or OneDrive

**Fix**: current scripts handle spaces and non-ASCII (tested with
`D:\Games\PC Test`). For OneDrive, right-click → “Always keep on this device” first.

### B7. `No Python with tkinter found`

**Fix**: install 64-bit CPython 3.9–3.13 from python.org with **tcl/tk and IDLE**
checked, or pass `-Python "C:\...\python.exe"`.

### B8. Typing `python` opens the Microsoft Store

**Fix**: disable the App Execution Aliases for `python.exe` / `python3.exe`, or use
`py -3`.

### B9. `This Python's tkinter is broken`

**Cause**: `import tkinter` succeeds but Tcl/Tk data is missing, so no window can be
created. **Fix**: reinstall official CPython with tcl/tk. Since 1.5.1 the build script
actually creates a Tk root to detect this and skips broken interpreters instead of
producing a windowless exe.

### B10. `pip install failed`

**Fix**: use a mirror (`-i https://pypi.tuna.tsinghua.edu.cn/simple`), or `-SkipDeps`
when dependencies already exist; avoid installing into restricted system locations.

### B11. PyInstaller `PermissionError` / cannot delete `build`

**Cause**: previous exe still running, or antivirus lock.
**Fix**: close `StarmakerSaveEditor.exe`, delete `build\` and `dist\`, whitelist the
folder.

### B12. 32-bit Python

**Fix**: use 64-bit Python; the game and plugin are 64-bit only.

### B13. Build succeeded but no exe in `dist\`

**Cause**: antivirus deleted it. **Fix**: whitelist the repo, rebuild, check quarantine.

### B14. `NativeCommandError` from PyInstaller on PowerShell 5.1

**Cause**: old script treated PyInstaller stderr as fatal.
**Fix**: update the scripts (fixed in 1.5.1, tested on PS 5.1 and 7); workaround is
building with `pwsh` 7.

### B15. DLL is locked while building the plugin

**Cause**: the game is running. **Fix**: quit the game first, or build to `dist\` and
copy afterwards.

---

## C. Install and load

### C1. No `live_trainer.log` at all

**Cause**: BepInEx not active, or the DLL is in the wrong place.
**Fix**: check `BepInEx\LogOutput.log`; DLL must be exactly
`BepInEx\plugins\StarmakerLiveTrainer.dll` (no extra folder); launch
`Starmaker Story.exe` directly.

### C2. BepInEx 6 / IL2CPP installed

**Cause**: this plugin is a Mono assembly; BepInEx 6 will not load it.
**Fix**: switch to BepInEx 5.4.x x64 (Mono).

### C3. 32-bit game or OS

**Fix**: unsupported; 64-bit 1.8B only.

### C4. DLL blocked as “from the internet”

**Fix**: right-click → Properties → Unblock, or `Unblock-File` on the DLL.

### C5. Conflicts with other BepInEx plugins

**Fix**: start with only this plugin, then add others back one by one. Gallery/speedup
mods usually coexist, but two writers on one variable will overwrite each other.

### C6. Two trainers writing at once

**Fix**: one writer at a time — plugin while playing, editor while the game is closed.
If the editor reports it is auto re-applying while the game runs, do not write again
manually.

---

## D. Plugin at runtime

### D1. Panel does not appear

**Order**: press `F8` → check the log for “面板已自动打开” → verify
`进入游戏自动打开面板` is true → switch exclusive fullscreen to borderless/windowed →
move the game to the primary monitor → close overlays (Steam/RTSS).

### D2. `热键无效：XXX`

**Cause**: invalid key name in the cfg. **Fix**: use KeyCode names such as `F8`,
`F7`, `F9`, `F10`, `Insert`; restart the game.

### D3. F8 does nothing but the log is fine

**Cause**: hotkey stolen by another app. **Fix**: change the hotkey in the cfg, or use
the on-panel toggle.

### D4. “变量太少，继续等待…”

**Cause**: variables not initialised yet. **Fix**: load a save, or click “重连”.

### D5. Connected, but fewer than 64 groups / 1926 items

**Cause**: not 1.8B, or a mod replaced the variable manager.
**Fix**: available variables still work; restore 1.8B or remove the conflicting mod.

### D6. Panel invisible or unclickable in fullscreen

**Fix**: use borderless/windowed; exclusive fullscreen hides IMGUI.

### D7. Wrong text size or misaligned buttons

**Cause**: Windows scaling vs game DPI. **Fix**: the log prints `推断缩放=`; use a fixed
resolution, restart, keep the game on a monitor with matching scaling.

### D8. Clicking the panel also clicks the game

**Fix**: enable `打开面板时屏蔽游戏点击`; click the game window once before pressing F8.

### D9. IME breaks hotkeys

**Fix**: switch to English input, or use F-keys.

### D10. Value does not stick / “写入未生效”

**Cause**: declared type mismatch, or the game recomputes that variable every frame.
**Fix**: check the declared type on the Variables page (boolean/number/string); numeric
fields accept numbers only; recomputed values will be overwritten — game behaviour, not
a bug.

### D11. Value changed but the HUD does not update

**Fix**: open a menu / change scene / save-load to refresh the cached text.

### D12. Changes vanish after loading a save

**Cause**: the plugin edits memory; loading overwrites it.
**Fix**: persist with the save editor, or save in-game after editing.

### D13. “All success” stalls the story

**Cause**: marking in-progress branches successful without prerequisites.
**Fix**: use Undo; set branches individually; run the editor’s save health check →
one-click repair.

### D14. Exclusive and shared route both on

**Fix**: click “独享” or “共享” again on the panel (they clear each other), or repair
via the editor.

### D15. Crash / Unity exception

**Fix**: remove the plugin and launch once to confirm the base game is fine; read the
final stack trace in `LogOutput.log`; attach it to your report.

### D16. Panel stutters

**Cause**: 1926 rows rendered at once. **Fix**: use search filtering; close the panel
after editing.

### D17. Character rows show an initial instead of a portrait

**Cause**: built without `portraits.dat`. **Fix**:
`python tools\build_assets.py --assets <dir> --out data`, rebuild with
`-Portraits data\portraits.dat`. Placeholders are expected without assets.

### D18. “立绘解码失败” / “立绘载入失败”

**Cause**: corrupted `portraits.dat` or not UTF-8 TSV. **Fix**: regenerate; each line is
`key<TAB>Chinese<TAB>English<TAB>base64`.

### D19. Gallery/achievement unlocked but no popup

**Fix**: change scene or restart; confirm the unlock targeted the loaded slot.

### D20. Can the plugin corrupt saves?

**No.** It only edits memory. Use the editor for file writes (it backs up first).

---

## E. Save editor

### E1. Double-click shows no window

**Cause**: antivirus, or an old exe built with broken tkinter.
**Fix**: whitelist; confirm the exe is ~18–20 MB; rebuild with current scripts; run from
a console to see the error.

### E2. Missing `VCRUNTIME140.dll` / `python3xx.dll`

**Fix**: rebuild with `--onefile` (bundles runtime); install VC++ 2015-2022 redist;
Windows 10 1809+ recommended.

### E3. “未找到存档，请先运行游戏并保存一次”

**Fix**: save once in-game, or pick the save folder manually. Default:
`%USERPROFILE%\AppData\LocalLow\Arvus Games\Starmaker Story\Saves`.

### E4. Save folder missing after switching Windows users / OneDrive redirect

**Fix**: copy `AppData\LocalLow\Arvus Games\...` from the old profile, or re-point the
folder in the UI.

### E5. Empty slot list / one slot fails to load

**Cause**: corrupted or foreign `SAVE.GZ`. **Fix**: try another slot, restore a backup,
make sure you selected a `NANOSAVE_*` directory.

### E6. “写入失败” / file in use

**Fix**: close the game, pause OneDrive/Steam Cloud, or use auto re-apply mode.

### E7. Access denied / read-only

**Fix**: clear the read-only attribute, move the game out of `Program Files`, run as the
same user that owns the save.

### E8. Write succeeds but the game ignores it

**Cause**: wrong slot, in-game autosave overwrote it, cloud rollback.
**Fix**: verify the slot timestamp; avoid loading an older autosave; disable cloud sync.

### E9. Negative or astronomical cash

**Cause**: manual edit bypassing clamping, or an old bug.
**Fix**: apply a preset (cap 9,999,999); health check → repair; never type above the cap.

### E10. A quest is both success and failure / exclusive + shared

**Fix**: reset that row in the Quest board, or health check → one-click repair.

### E11. Bad ending after “all success”

**Cause**: good and bad ending flags both lit. **Fix**: repair, or clear story progress
and set branches individually.

### E12. Gallery not fully unlocked

**Cause**: `gallery_keys.gz` missing and no fallback file.
**Fix**: ensure `data\gallery_keys.gz` exists (shipped); the build embeds it; the editor
can also fall back to the game's gallery XML.

### E13. Achievements not unlocked

**Cause**: variable names changed with the game version, or the save has no achievement
fields. **Fix**: search `Achievement` in All Variables; otherwise wait for a data update.

### E14. Character portrait shows `?`

**Cause**: exe built without `ui_assets.zip`. **Fix**: rebuild with
`-Assets data\ui_assets.zip`; placeholder is expected without assets.

### E15. Flat background instead of day/night/tech art

**Fix**: rebuild with assets, or switch themes in Settings/Background (solid colours
without art).

### E16. Chinese renders as boxes

**Fix**: install the Chinese language pack / Microsoft YaHei, or switch the UI to
English.

### E17. Blurry or overlapping UI on high-DPI

**Fix**: exe → Properties → Compatibility → Change high DPI settings → System
(Enhanced); or test at 100%/125%.

### E18. Wrong save path remembered and cannot be changed

**Fix**: close the app, delete `%APPDATA%\StarmakerTrainer\config.json`, re-select.

### E19. Where are the backups?

`_一键修改器备份\` inside the save folder, plus `*.bak_*` next to `SAVE.GZ`.

### E20. Restoring a backup fails

**Fix**: close the game, check permissions, verify the backup size, try an older one.

### E21. Health check reports errors but which fix?

Click “修复全部问题”; it repairs by category and reports how many items changed. Re-run
the check to confirm 0 errors.

### E22. `--check` is not 10/10

**Cause**: no save yet, corrupted save, read-only folder.
**Fix**: save once in-game; read `check.log` for the failing item; use a writable folder.

### E23. “Launch game” does nothing

**Fix**: set the folder containing `Starmaker Story.exe`; do not rename the exe.

### E24. Language choice not saved

**Fix**: exit normally (config is written on exit); ensure
`%APPDATA%\StarmakerTrainer` is writable.

---

## F. New machine, new OS, game updates

### F1. Can I copy the exe to another PC?

**Yes.** The single-file exe bundles Python and dependencies. Save paths are resolved
per user on the target machine.

### F2. Saves did not follow the exe

**Cause**: saves live in `LocalLow`. **Fix**: copy `Saves\NANOSAVE_*` to the same path
on the new machine (let the game create one save first).

### F3. Steam Cloud overwrote the edits

**Fix**: quit the game, pause cloud sync, write, verify offline once, then re-enable.

### F4. Features break or group count drops after a game update

**Cause**: renamed/retyped variables. **Fix**: the plugin exports `vars_dump.tsv`;
compare with the Variables page. The data tables must be regenerated
(`tools/gen_char_data.py`) — version adaptation, not a config issue.

### F5. Reinstalled OS / moved the game

**Fix**: plugin DLL and cfg live inside the game folder and move with it; re-point the
editor; rebuild the repo anywhere (no absolute paths).

### F6. Build fails on another machine

**Fix**: walk section B. Minimum: game files + VS Build Tools (plugin) / official Python
with tkinter (editor).

### F7. Keep an older trainer alongside

**Fix**: separate folders; only one same-named DLL can live in `plugins` — back up
before overwriting.

---

## G. Compatibility

### G1. Game is not 1.8B

**Symptom**: connects but variables are missing, or branch check is below 168.
**Fix**: partial functionality only; full features require 1.8B. Do not mix data tables.

### G2. Running alongside Cheat Engine / other trainers

**Fix**: one writer per variable; CE-locked addresses override plugin writes.

### G3. Translation patches

**Fix**: text-only patches are fine; if the patch replaces assemblies and changes types,
treat it as G1.

### G4. Modified game files

**Fix**: verify game integrity before installing; replaced `Managed` assemblies can break
both build and load.

### G5. ARM Windows / virtual machines

**Fix**: may run under x64 emulation, but BepInEx injection and IMGUI overlays are not
guaranteed.

---

## H. Uninstall and rollback

### H1. Remove the plugin

Delete `BepInEx\plugins\StarmakerLiveTrainer.dll`; optionally delete
`BepInEx\config\starmaker.live.trainer.cfg`, `live_trainer.log`, `vars_dump.tsv`.
Keep BepInEx itself if other plugins need it.

### H2. Remove the editor

Delete the exe and `%APPDATA%\StarmakerTrainer\` (settings only); delete `*.bak_*` and
`_一键修改器备份\` as needed.

### H3. Full rollback

Restore the earliest backup over `SAVE.GZ`, restore `GalleryModSave.txt` too, then load
the save in-game. Restoring only `SAVE.GZ` can leave an edited gallery file behind.

---

## I. What to include in a bug report

1. Game version (1.8B?), Windows version, 64-bit?
2. `live_trainer.log` and `BepInEx\LogOutput.log` (last 50 lines each).
3. `check.log`, a screenshot, and which button you pressed.
4. Reproduction steps from launch to failure.
5. Other mods / trainers / translation patches installed.

With these, almost every issue can be diagnosed without remote access.

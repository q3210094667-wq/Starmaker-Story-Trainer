# Install

Two independent tools. Install either or both.

* [A. Live plugin](#a-live-plugin-inside-the-game)
* [B. Save editor](#b-save-editor-standalone-exe)
* [C. Optional artwork](#c-optional-artwork)
* [D. Verify](#d-verify)
* [E. Uninstall](#e-uninstall)

---

## A. Live plugin (inside the game)

### A1. Prerequisites

1. **Starmaker Story 1.8B**, 64-bit build, installed and able to start once.
2. **BepInEx 5.4.x x64 (Mono)**. Download `BepInEx_win_x64_5.4.23.x.zip` from
   the official BepInEx releases page (do **not** use BepInEx 6 / IL2CPP — the
   plugin targets Unity Mono).
3. .NET Framework 4.x (present on Windows 10/11 by default).
4. **Windows PowerShell 5.1 or PowerShell 7** for building — both are tested
   since 1.5.1. If scripts are blocked, run
   `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-all.ps1 -GameDir "..."`.
   Every build/runtime failure mode is catalogued in [FAQ.md](FAQ.md).

Install BepInEx into the game folder:

1. Extract the BepInEx zip **into** the folder that contains
   `Starmaker Story.exe`. You should end up with:
   ```
   Starmaker Story.exe
   doorstop_config.ini
   winhttp.dll
   BepInEx\core\BepInEx.dll
   ```
2. Start the game once, then quit. BepInEx creates `BepInEx\plugins`,
   `BepInEx\config` and `BepInEx\LogOutput.log`. If those appear, BepInEx works.

### A2. Build and install the plugin

Requires Visual Studio 2022 **Build Tools** (workload ".NET desktop build
tools") or any Roslyn `csc.exe`.

```powershell
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Install
```

What the script does:

* checks that `Starmaker Story.exe`, `Starmaker Story_Data\Managed`,
  `BepInEx\core` and all required assemblies exist;
* locates `csc.exe` (VS 2022 / vswhere);
* compiles `LiveTrainer.cs` + `Data.g.cs` against the game's own assemblies;
* with `-Install`, copies `StarmakerLiveTrainer.dll` into `BepInEx\plugins`.

Prefer no artwork? Add nothing. Prefer portraits? See [C](#c-optional-artwork).

### A3. First run

Start the game. The panel opens automatically (config default) and
`live_trainer.log` in the game folder should contain:

```
插件已加载，等待游戏初始化…
扫描完成：● 已连接 64 组 / 1926 项
角色分支核对：有效 168 / 168 条，全部对得上
面板已自动打开
```

`F8` toggles the panel. If the log says `未连接`, see
[TROUBLESHOOTING](TROUBLESHOOTING.md).

### A4. Config

`BepInEx\config\starmaker.live.trainer.cfg` (created on first run):

| Key | Default | Meaning |
|---|---|---|
| `开关面板` | `F8` | toggle panel |
| `一键全能` | `F7` | money + unlocks + all quests + uniform routes |
| `资金拉满` | `F9` | economy only |
| `全部解锁` | `F10` | locations / outfits / items / gallery |
| `进入游戏自动打开面板` | `true` | open on load |
| `启动自检` | `false` | write a test value and restore it, log the result |
| `打开面板时屏蔽游戏点击` | `true` | clicks on the panel do not reach the game |
| `启动页` | `0` | 0 preset, 1 variables, 2 character quests, 3 about |

---

## B. Save editor (standalone .exe)

### B1. Use a prebuilt exe

Copy `StarmakerSaveEditor.exe` anywhere (Desktop, USB stick). Double-click.
No Python, no runtime, no installer needed. The editor finds saves at:

```
%USERPROFILE%\AppData\LocalLow\Arvus Games\Starmaker Story\Saves
```

If your saves live elsewhere, set the path in the editor (it is remembered in
`%APPDATA%\StarmakerTrainer\config.json`).

### B2. Build it yourself

```powershell
py -3 -m pip install -r src\save-editor\requirements.txt -r src\save-editor\requirements-build.txt
.\src\save-editor\build.ps1
```

Useful switches:

| Switch | Effect |
|---|---|
| `-Assets data\ui_assets.zip` | embed portraits/backgrounds |
| `-Icon app.ico` | custom exe icon |
| `-Onedir` | folder build (faster start, easier debugging) |
| `-SkipDeps` | do not run pip |
| `-OutDir D:\out` | output folder |

The build script **refuses to finish** if the selected Python has a broken
tkinter (it would otherwise produce a window-less exe). If that happens, pass
`-Python "C:\Users\<you>\AppData\Local\Programs\Python\Python312\python.exe"`
from the official python.org installer.

### B3. Run from source

```powershell
python src\save-editor\starmaker_save_editor.py
```

Requires Python 3.9+ with tkinter and Pillow (`pip install -r requirements.txt`).

---

## C. Optional artwork

Artwork is **not** distributed. Rebuild it from your own copy:

1. You need a folder with `portraits.json` (`{"ana": {"cn": "安娜", "en": "Anna",
   "img": "<base64 jpg>"}}`) and `bg_day.jpg`, `bg_night.jpg`, `bg_tech.jpg`.
2. Run:

   ```powershell
   python tools\build_assets.py --assets "D:\my-art" --out data
   ```

   Outputs `data\portraits.dat` (for the plugin) and `data\ui_assets.zip` (for
   the editor). Both are git-ignored.
3. Rebuild the plugin with `-Portraits data\portraits.dat`; rebuild the editor
   with `-Assets data\ui_assets.zip`.

Without artwork everything still works: character rows show the first character
of the name, backgrounds are solid colours, and the gallery unlock list still
loads from `data\gallery_keys.gz`.

---

## D. Verify

**Plugin** — after starting the game, check `live_trainer.log` for
`已连接 64 组 / 1926 项` and `角色分支核对：有效 168 / 168 条`.

**Save editor** — no UI needed:

```powershell
.\dist\StarmakerSaveEditor.exe --check
type .\dist\check.log
```

Expected tail: `合计 10/10 通过`. The check writes to a temporary copy, restores
the original, and verifies byte equality.

**Reproducible data tables**:

```powershell
python tools\gen_char_data.py --out build\Data.check.cs
# then diff build\Data.check.cs against src\live-plugin\Data.g.cs (comments aside)
```

---

## E. Uninstall

* Plugin: delete `BepInEx\plugins\StarmakerLiveTrainer.dll` (and optionally
  `BepInEx\config\starmaker.live.trainer.cfg`, `live_trainer.log`,
  `vars_dump.tsv`).
* Editor: delete the exe and `%APPDATA%\StarmakerTrainer\` (settings only; saves
  are untouched). Backups made by the editor live next to each save as
  `*.bak_*`; delete them when you no longer need them.

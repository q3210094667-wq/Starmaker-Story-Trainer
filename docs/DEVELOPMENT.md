# Development

## Architecture

```
Game process
 └─ BepInEx 5 (Mono)
     └─ StarmakerLiveTrainer.dll
         ├─ LiveTrainer.cs     MonoBehaviour: IMGUI panel, scanning, writers
         └─ Data.g.cs          45 CharDef + suffix/direct translation tables (generated)

Save folder
 └─ NANOSAVE_xxxx/SAVE.GZ (gzip JSON)
     └─ starmaker_save_editor.py  tkinter UI + parser + writer + self-check
```

Both read the same conceptual model: `(group, name) -> typed value`. The plugin
talks to the live `GlobalNameVariablesManager`; the editor talks to the
serialized JSON inside `SAVE.GZ`.

## Live plugin

Key APIs (GameCreator runtime):

```csharp
GlobalNameVariablesManager.Instance.Get(asset, name)
GlobalNameVariablesManager.Instance.Set(asset, name, value)
Resources.FindObjectsOfTypeAll<GlobalNameVariables>()   // enumerate assets
asset.NameList.TypeIds                                // declared types, via reflection
```

Notes:

* `TypeIds` must be read with
  `BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance`.
* Values arrive as `boolean` / `number` / `string` / `game-object` / `vector3`.
  Numbers are boxed `double`; writing requires the exact declared type.
* The scan produces 64 groups / 1926 variables on 1.8B. Missing groups are not
  fatal — the panel shows what it found.
* Character names are resolved through `Data.Chars` match lists, then suffixed
  variables (`_done`, `_fail`, `_solo`, `_share`, ...) are mapped onto the
  character. `tools/gen_char_data.py` regenerates `Data.g.cs` from the Python
  tables so both tools agree.

Writing rules:

* Never write a value the game cannot parse (type mismatch → exception inside
  Unity, panel dies).
* Clamp money to `0..9_999_999`; the game multiplies these ints elsewhere.
* Route flags are mutually exclusive: setting solo clears share and vice versa.
* After a write, re-read and compare; if it differs, surface a toast instead of
  silently pretending success.

## Save editor

* `SAVE.GZ` is gzip-compressed JSON: `{ "name": {"type": "...", "value": ...} }`.
* Read → keep the original bytes → write to a temp file → verify by re-parsing →
  replace atomically. The self-test asserts byte-identical restore from backup.
* `--check` runs 10 checks and writes `check.log`; `--selftest` runs the
  extended suite.
* Asset lookup order: `sys._MEIPASS` (PyInstaller) → script/exe dir →
  `<dir>/data` → parent dirs' `data` → game folder fallback. This is what makes
  a clean clone work without any embedded artwork.
* UI scale: tkinter uses logical pixels; the editor adapts to DPI internally.

## Data tables

`starmaker_save_editor.py` owns:

* `CHARACTERS` — key, cn, en, match suffixes, done/solo/share/fail lists
* `SUFFIX_CN` — variable suffix → Chinese meaning
* `DIRECT_CN` — exact key → Chinese meaning

Regenerate the C# mirror:

```powershell
python tools\gen_char_data.py
```

`tools/ci.ps1` fails if `Data.g.cs` drifts from the Python tables (comments
ignored), and also blocks game files/binaries from being committed.

## Build matrix

| Target | Command | Output |
|---|---|---|
| Plugin, no art | `src\live-plugin\build.ps1 -GameDir <game>` | `dist\StarmakerLiveTrainer.dll` (~58 KB) |
| Plugin, art | add `-Portraits data\portraits.dat` | ~620 KB |
| Editor, no art | `src\save-editor\build.ps1` | `dist\StarmakerSaveEditor.exe` (~18 MB) |
| Editor, art | add `-Assets data\ui_assets.zip` | ~20 MB |
| Art bundles | `python tools\build_assets.py --assets <dir> --out data` | `portraits.dat`, `ui_assets.zip` |

Compiler: Roslyn `csc` from VS 2022 Build Tools, `/nostdlib+`, references taken
from `Starmaker Story_Data\Managed` plus `BepInEx\core\BepInEx.dll`. No .NET SDK,
no NuGet, no Unity project needed.

## Tests

1. `StarmakerSaveEditor.exe --check` → `合计 10/10 通过`.
2. Plugin startup log → `已连接 64 组 / 1926 项`, `角色分支核对：有效 168 / 168 条`.
3. No-art build → log contains `立绘资源没打包进来（portraits.dat）` and the panel
   still renders placeholders (verified).
4. `gen_char_data.py` output equals the committed `Data.g.cs` (run
   `tools/ci.ps1`).

## Adding a character

1. Add an entry to `CHARACTERS` in the Python source (key, cn, en, match, done,
   solo, share, fail).
2. Run `python tools\gen_char_data.py`.
3. Rebuild both tools. The task board picks it up automatically; no UI code.
4. If the character has no dedicated route variable, leave `solo`/`share` empty —
   the panel greys those buttons out instead of writing garbage.

## Release checklist

- [ ] `git status` clean, no `dist/`, no `portraits.dat`, no saves
- [ ] `--check` 10/10 on a machine with the game closed
- [ ] plugin log 168/168, portraits count matches the bundle (or the graceful
      fallback message when building without art)
- [ ] README / docs updated, version bumped in the panel title
- [ ] `git tag vX.Y.Z` and push tags

---

## 中文摘要

* 两个工具共用一套数据：内置插件读写游戏运行时的
  `GlobalNameVariablesManager`，外置修改器读写 `SAVE.GZ` 里的 JSON。
* `Data.g.cs` 由 Python 数据表生成，CI 会校验是否漂移；改角色只改 Python，
  再跑 `tools/gen_char_data.py`。
* 编译插件只需要 VS2022 Build Tools 的 `csc` 和游戏自带程序集；编译外置只需要
  带 tkinter 的官方 Python + PyInstaller。
* 验收：外置 `--check` 必须 10/10；插件日志必须是 168/168；无素材编译必须
  打印“立绘资源没打包进来”且界面正常。
* 发布前确认仓库里没有 `dist/`、`portraits.dat`、`ui_assets.zip`、存档。

# 安装

两个互相独立的工具，装哪个都行，也可以都装。

* [A. 内置实时插件](#a-内置实时插件游戏内)
* [B. 外置存档修改器](#b-外置存档修改器单文件-exe)
* [C. 可选素材（立绘/背景）](#c-可选素材立绘背景)
* [D. 验收](#d-验收)
* [E. 卸载](#e-卸载)

---

## A. 内置实时插件（游戏内）

### A1. 前置条件

1. **Starmaker Story 1.8B** 64 位版本，能正常启动一次。
2. **BepInEx 5.4.x x64（Mono）**，官方 Release 里的
   `BepInEx_win_x64_5.4.23.x.zip`。**不要**用 BepInEx 6 / IL2CPP，本插件针对
   Unity Mono 编译。
3. .NET Framework 4.x（Win10/11 默认自带）。
4. 构建用 **Windows PowerShell 5.1 或 PowerShell 7 均可**（1.5.1 起两者都实测通过）。
   执行策略受限时用
   `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-all.ps1 -GameDir "..."`。
   所有构建期与运行期异常见 [FAQ.zh-CN.md](FAQ.zh-CN.md)。

把 BepInEx 解压到**包含 `Starmaker Story.exe` 的那个目录**，解压后应是：

```
Starmaker Story.exe
doorstop_config.ini
winhttp.dll
BepInEx\core\BepInEx.dll
```

启动一次游戏再退出。若出现 `BepInEx\plugins`、`BepInEx\config`、
`BepInEx\LogOutput.log`，说明 BepInEx 正常。

### A2. 编译并安装插件

需要 Visual Studio 2022 **Build Tools**（勾选“.NET 桌面生成工具”），或任意
Roslyn `csc.exe`。

```powershell
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Install
```

脚本会：

* 检查 `Starmaker Story.exe`、`Starmaker Story_Data\Managed`、`BepInEx\core`
  和全部依赖程序集是否存在；
* 自动定位 `csc.exe`（VS2022 / vswhere）；
* 用游戏自带程序集编译 `LiveTrainer.cs` + `Data.g.cs`；
* 带 `-Install` 时把 `StarmakerLiveTrainer.dll` 复制进 `BepInEx\plugins`。

不带素材也能编译；要立绘见 [C](#c-可选素材立绘背景)。

### A3. 首次运行

启动游戏，面板会自动打开（默认配置），游戏目录下 `live_trainer.log` 应出现：

```
插件已加载，等待游戏初始化…
扫描完成：● 已连接 64 组 / 1926 项
角色分支核对：有效 168 / 168 条，全部对得上
面板已自动打开
```

`F8` 开关面板。若日志显示“未连接”，看
[排错文档](TROUBLESHOOTING.zh-CN.md)。

### A4. 配置

`BepInEx\config\starmaker.live.trainer.cfg`（首次运行自动生成）：

| 配置项 | 默认 | 含义 |
|---|---|---|
| `开关面板` | `F8` | 开关面板 |
| `一键全能` | `F7` | 资金 + 解锁 + 全任务成功 + 路线统一 |
| `资金拉满` | `F9` | 只改经济 |
| `全部解锁` | `F10` | 地点 / 服装 / 道具 / 画廊 |
| `进入游戏自动打开面板` | `true` | 进游戏自动显示 |
| `启动自检` | `false` | 写测试值再还原并记录日志 |
| `打开面板时屏蔽游戏点击` | `true` | 点面板不会穿透到游戏 |
| `启动页` | `0` | 0 预设、1 变量、2 角色任务、3 关于 |

---

## B. 外置存档修改器（单文件 exe）

### B1. 直接用现成 exe

把 `StarmakerSaveEditor.exe` 放到任意位置（桌面、U 盘都行），双击即可。
不需要 Python、不需要运行库、不需要安装。

默认存档目录：

```
%USERPROFILE%\AppData\LocalLow\Arvus Games\Starmaker Story\Saves
```

存档不在默认位置时，可在界面里改路径，设置会记在
`%APPDATA%\StarmakerTrainer\config.json`。

### B2. 自己编译

```powershell
py -3 -m pip install -r src\save-editor\requirements.txt -r src\save-editor\requirements-build.txt
.\src\save-editor\build.ps1
```

常用参数：

| 参数 | 作用 |
|---|---|
| `-Assets data\ui_assets.zip` | 内嵌立绘/背景 |
| `-Icon app.ico` | 自定义图标 |
| `-Onedir` | 输出文件夹版（启动更快，便于排查） |
| `-SkipDeps` | 跳过 pip |
| `-OutDir D:\out` | 指定输出目录 |

如果所选 Python 的 tkinter 是坏的，脚本会**直接报错终止**（否则会编出一个
没有窗口的 exe）。此时用 python.org 官方安装包，并指定
`-Python "C:\Users\<你>\AppData\Local\Programs\Python\Python312\python.exe"`。

### B3. 从源码运行

```powershell
python src\save-editor\starmaker_save_editor.py
```

需要 Python 3.9+（带 tkinter）和 Pillow（`pip install -r requirements.txt`）。

---

## C. 可选素材（立绘/背景）

仓库**不发布**任何游戏素材。用自己的游戏提取物重新打包：

1. 准备一个目录，含 `portraits.json`（结构：`{"ana": {"cn": "安娜", "en":
   "Anna", "img": "<base64 jpg>"}}`）以及 `bg_day.jpg`、`bg_night.jpg`、
   `bg_tech.jpg`。
2. 执行：

   ```powershell
   python tools\build_assets.py --assets "D:\我的素材" --out data
   ```

   生成 `data\portraits.dat`（给插件）和 `data\ui_assets.zip`（给外置修改器）。
   两者都已被 git 忽略。
3. 插件加 `-Portraits data\portraits.dat` 重新编译；外置加
   `-Assets data\ui_assets.zip` 重新编译。

没有素材也完全可用：角色行显示名字首字，背景为纯色，画廊解锁仍会读取
`data\gallery_keys.gz`。

---

## D. 验收

**插件**：启动游戏后看 `live_trainer.log`，应出现
`已连接 64 组 / 1926 项` 与 `角色分支核对：有效 168 / 168 条`。

**外置修改器**：不用开界面：

```powershell
.\dist\StarmakerSaveEditor.exe --check
type .\dist\check.log
```

末尾应为 `合计 10/10 通过`。自检在临时副本上写入，最后按字节还原原存档。

**数据表可复现**：

```powershell
python tools\gen_char_data.py --out build\Data.check.cs
# 忽略注释后，应与 src\live-plugin\Data.g.cs 完全一致
```

---

## E. 卸载

* 插件：删除 `BepInEx\plugins\StarmakerLiveTrainer.dll`，可选删除
  `BepInEx\config\starmaker.live.trainer.cfg`、`live_trainer.log`、
  `vars_dump.tsv`。
* 外置：删除 exe 和 `%APPDATA%\StarmakerTrainer\`（只存设置，不碰存档）。
  修改器生成的备份是存档旁的 `*.bak_*`，不需要时自行删除。

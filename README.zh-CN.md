# Starmaker Story 全能修改器

面向 **Starmaker Story 1.8B**（单机）的一体化修改器，由两个共用同一套数据表的组件组成：

| 组件 | 运行位置 | 作用 |
|---|---|---|
| **内置实时插件**（`src/live-plugin`） | 游戏进程内，依赖 BepInEx 5 | 游戏**运行中**直接改金钱、粉丝、解锁、任务分支、角色路线 |
| **外置存档修改器**（`src/save-editor`） | 独立 Windows 程序（单文件 exe） | 离线改全部存档字段、逐分支任务控制、存档体检修复、画廊/成就解锁 |

两者都支持**中英界面切换**；缺少可选素材包时会自动降级（立绘变首字/`?` 占位，背景变纯色），不会报错。

> 本仓库**不含任何游戏本体与游戏素材**，只有源码和构建脚本。详见 [NOTICE.md](NOTICE.md)。

## 功能

**内置实时插件**

* 运行时连接 64 组 / 1926 项 GameCreator 全局变量。
* 一键全能：金钱、粉丝、收入、解锁、剧情、路线、画廊一次到位。
* 角色任务板：逐分支成功/失败，独享/共享路线切换。
* 一键全独享、一键全共享。
* 45 位角色，带立绘 + 中英名字。
* 角色搜索、分支展开、撤销、屏幕提示。
* 热键：`F8` 面板、`F7` 一键全能、`F9` 资金拉满、`F10` 全部解锁（可改）。

**外置存档修改器**

* 自动定位存档目录与全部槽位，单档解析 1400+ 变量。
* 一键预设（独享/共享、资金、解锁、清剧情、成就）。
* 任务板按角色分组，每个分支可切成功/失败。
* 全变量浏览器，支持搜索，英文键名带中文注解。
* 存档体检 + 一键修复（资金溢出、天数/现金不一致、独享+共享冲突、成功+失败并存）。
* 内置自检：`--check` 跑 10 项读写往返测试。
* 三套背景主题（白天/黑夜/科技），可切换并记忆。

## 快速开始

### 1. 内置插件（游戏内实时）

```powershell
# 前置：游戏本体、BepInEx 5.4.x（x64 / Mono）、.NET Framework 4.x
git clone https://github.com/q3210094667-wq/Starmaker-Story-Trainer.git
cd Starmaker-Story-Trainer
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Install
```

不带素材包也能编译（约 2 秒），角色行显示首字占位。要嵌入自己从游戏里提取的立绘：

```powershell
python tools\build_assets.py --assets "D:\我的素材" --out data
.\src\live-plugin\build.ps1 -GameDir "D:\Games\PC" -Portraits data\portraits.dat -Install
```

### 2. 外置存档修改器（单文件 exe）

```powershell
py -3 -m pip install -r src\save-editor\requirements.txt -r src\save-editor\requirements-build.txt
.\src\save-editor\build.ps1
# 产物：dist\StarmakerSaveEditor.exe（单文件，目标电脑不需要装 Python）
```

也可直接从源码运行：`python src\save-editor\starmaker_save_editor.py`

不碰存档的验收方式：

```powershell
.\dist\StarmakerSaveEditor.exe --check   # 生成 check.log，应显示“合计 10/10 通过”
```

## 环境要求

* Windows 10/11 x64，已安装 **Starmaker Story 1.8B**。
* 内置插件：BepInEx **5.4.x**（x64、Mono）。BepInEx 6 / IL2CPP 加载不了。
* 编译插件：VS 2022 Build Tools 的 Roslyn `csc`（无需 .NET SDK）。
* 编译外置：Python 3.9–3.13，且**必须带 tkinter**（python.org 官方安装包），Pillow、PyInstaller。
* 运行成品 exe：无额外依赖。

## 目录结构

```
src/live-plugin/     实时插件源码 + 构建脚本
src/save-editor/     存档修改器源码 + 依赖清单 + 构建脚本
tools/               素材打包、数据表生成、角色导出、本地 CI
data/                gallery_keys.gz（仅键名清单）
docs/                安装 / 使用 / 开发 / 排错（中英双语）
```

## 文档

* [docs/INSTALL.zh-CN.md](docs/INSTALL.zh-CN.md) — 安装步骤 ·
  [English](docs/INSTALL.md)
* [docs/USAGE.zh-CN.md](docs/USAGE.zh-CN.md) — 每个板块与热键 ·
  [English](docs/USAGE.md)
* [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — 架构、数据表、测试
* [docs/FAQ.zh-CN.md](docs/FAQ.zh-CN.md) — **全量情况与解决方法**（下载、编译、
  安装、运行、存档、换机、卸载，70+ 条）· [English](docs/FAQ.md)
* [docs/TROUBLESHOOTING.zh-CN.md](docs/TROUBLESHOOTING.zh-CN.md) — 面板不显示、
  未连接、缩放、tkinter、占位图 ·
  [English](docs/TROUBLESHOOTING.md)

## 兼容与安全

* 写入前**自动备份**存档（自检已验证可字节级还原）。
* 金额写入自动夹取安全区间，避免游戏 int 字段溢出成负数。
* 自动检测并修复路线冲突（独享+共享、成功+失败并存）。
* 插件通过游戏自身的 `GlobalNameVariablesManager` 写入，游戏立刻生效，无需重读存档。
* 仅限离线单机；写入时不要同时开云同步。

## 许可

代码采用 MIT；游戏素材权利归原权利方，见 [LICENSE](LICENSE) 与
[NOTICE.md](NOTICE.md)。

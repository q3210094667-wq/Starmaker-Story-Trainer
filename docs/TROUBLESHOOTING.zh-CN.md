# 排错

先看日志：

* 插件 — `<游戏目录>\live_trainer.log`、`<游戏目录>\BepInEx\LogOutput.log`
* 外置 — exe 旁的 `check.log`（`--check` 生成），以及界面弹窗

> 本页讲“为什么”和“怎么判”；**按阶段罗列的全部情况（下载、编译、安装、运行、
> 存档、换机、卸载，70+ 条）** 见 [FAQ.zh-CN.md](FAQ.zh-CN.md)。

## 内置插件

### 面板不出现

1. 有没有 `live_trainer.log`？没有说明 BepInEx 根本没加载插件。到
   `BepInEx\LogOutput.log` 搜 `StarmakerLiveTrainer`，看有没有
   `FileLoadException` / `TypeLoadException`。
2. 是不是 **BepInEx 5.x Mono x64**？BepInEx 6 / IL2CPP 会静默忽略这个 DLL。
3. `BepInEx\plugins\StarmakerLiveTrainer.dll` 在不在，大小是否为 0？
4. 按 `F8`，面板可能只是被关掉了（这时 `启动页` 配置无效）。
5. 独占全屏会盖住 IMGUI 覆盖层，改成无边框/窗口化。

### 显示“未连接” / “已连接 0 组”

插件加载了，但找不到 `GlobalNameVariablesManager`：

* 游戏版本不是 1.8B，类型被改名/搬走；
* 面板在游戏加载完成前就打开了：等主菜单出现后点面板里的“重连”，或重启；
* 被其他 mod 替换了变量管理器。

### 字/按钮过大或过小

插件按 `Screen.dpi / 96` 缩放，200% 系统缩放即 2.0。DPI 异常时把游戏设为固定
分辨率再重启。面板会把缩放夹在合理区间，并在启动时打印 `推断缩放=`。

### 点按钮没反应 / 点到了游戏

`打开面板时屏蔽游戏点击 = true` 会阻止穿透。若游戏仍有反应，是窗口失焦：
先点一下游戏窗口，再按 `F8`。

### 数值改了但游戏界面没变

部分 HUD 会缓存文本，打开菜单/切场景强制刷新即可。变量本身已经改掉
（刷新后到变量页回读确认）。

## 外置存档修改器

### 双击没反应

* 杀毒软件把无签名 PyInstaller exe 隔离了，加白名单。
* 用了 tkinter 损坏的 Python 打包 → 没有窗口。改用 python.org 官方解释器重新
  编译；构建脚本会直接拦住这种情况，但旧 exe 可能没这个检查。
* 用命令行运行看报错：`.\StarmakerSaveEditor.exe`。

### “未找到存档”

默认路径：`%USERPROFILE%\AppData\LocalLow\Arvus Games\Starmaker Story\Saves`。
便携版/绿色版可能改了 LocalLow，手动指定目录即可，设置存在
`%APPDATA%\StarmakerTrainer\config.json`。

### 立绘是 `?` 或首字

没有内嵌素材包。干净克隆默认就是这样，见 `tools/build_assets.py`。
其余功能（资金、任务、路线、画廊）不受影响。

### 画廊解锁没效果

`data/gallery_keys.gz` 缺失或读不出来。修改器会回退到游戏目录，但你的安装可能
没有那个目录。重新编译并在打包时带上该文件（`build.ps1` 检测到
`data/gallery_keys.gz` 会自动加）。

### “写入失败” / 存档被拒

* 游戏在运行并占用文件：关游戏，或让自动补写重试；
* 只读属性或云同步锁（OneDrive）：暂停同步；
* 修改器写入前一定备份，用 保险箱 → 还原选中备份 恢复。

### 资金变负数 / 变得极大

只有绕过夹取（手改存档）才会这样。打开 存档体检 → 一键修复，或用预设重设
（上限 9,999,999）。

## 通用

### 游戏更新后

变量名可能变化。看插件导出的 `<游戏目录>\vars_dump.tsv` 和变量页；某组消失
说明数据表要更新（`tools/gen_char_data.py`、`src/live-plugin/Data.g.cs`）。

### 备份在哪

* 外置：`<存档目录>\_一键修改器备份\`，以及 `SAVE.GZ` 旁的 `*.bak_*`。
* 插件：不写文件备份，只在内存里做“撤销”快照。

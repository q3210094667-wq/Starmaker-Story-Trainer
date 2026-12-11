# Usage

* [Live plugin](#live-plugin)
* [Save editor](#save-editor)
* [Recommended workflow](#recommended-workflow)
* [Safety rules](#safety-rules)

---

## Live plugin

Hotkeys (configurable): `F8` panel · `F7` everything · `F9` money · `F10` unlocks.

### Preset page

| Button | Effect |
|---|---|
| Everything · Solo | money + unlocks + all quests success + **every** character route solo |
| Everything · Shared | same, but every route shared |
| Money / Followers / Income | clamps to 9,999,999 / 999,999 / 9,999 |
| Story + locations + items | marks quest progress, unlocks locations, outfits, items, upgrades |
| Gallery unlock | unlocks every gallery key in `gallery_keys.gz` |
| Achievements | unlocks achievement flags |
| Clear story progress | resets quest flags to "not started" |
| Reset money to 500k | sane starting economy |
| Undo | restores the snapshot taken before the last one-click action |

Every one-click action first records the affected values, shows a toast with the
number of fields actually written, and can be undone once.

### Variables page

All 1926 variables, grouped by the 64 GameCreator groups. Search by English key
or Chinese annotation. Each row has **read value**, **edit box**, **write**, and
for booleans **on/off**. Values are written through
`GlobalNameVariablesManager.Set`, so the game sees them immediately.

### Character quests page

One row per character: portrait, 中文名, English name, status summary, and five
actions.

* **分支 / Branches** — expands the character's individual quest branches. Each
  branch has its own success/failure pair, so a character can have branch A
  success and branch B failure.
* **成功 / 失败** — sets all of that character's branches to success or failure.
* **独享 / 共享** — sets the route flag (exclusive vs shared).
* Header buttons: **全部：任务成功** (all characters succeed),
  **一键全独享**, **一键全共享**.
* Characters without a dedicated route flag are shown greyed out with a `—`
  explanation instead of a dead button.

Route semantics follow the game: "solo" means the character's route is exclusive,
"shared" means it can coexist with others. Setting one clears the opposite flag
so the save never ends up with both.

### About page

Connection state, variable/group counts, portrait count, hotkey list, log path.

---

## Save editor

Tabs on the left: 一键修改 · 任务板块 · 角色剧情 · 剧情节点 · 好感关系 ·
数值调整 · 剧情开关 · 全部变量 · 画廊 CG · 保险箱/时间机器 · 画廊备份 ·
设置/背景. Expert mode adds 未知值搜索 · 变量百科/诊断 · 自检/覆盖率.

### Top bar

* Slot selector — every `NANOSAVE_*` found, with timestamp and playtime.
* 刷新 — re-read the folder.
* 启动游戏 — starts `Starmaker Story.exe` if the path is configured.
* 语言 中 / 双 / 英 — Chinese, bilingual (中文 + English), English. Switches the
  whole UI immediately.

### 一键修改 (one-click)

Same semantics as the plugin. The two big buttons choose the route policy for
**all** characters; the smaller ones handle money, unlocks, gallery,
achievements, clearing progress and resetting money.

"写入存档" writes the file. If the game is running, the editor detects it and
offers auto-write (the game re-reads the save on next load; for instant changes
use the plugin).

### 任务板块 (task board)

Grouped by character, each branch a row with success/failure radio buttons and a
route toggle. This is the per-branch editor: unlike the one-click buttons, it
never touches other branches.

### 全部变量 (all variables)

Searchable table of every field in the selected save with type, current value
and a Chinese annotation for English keys. Double-click to edit; the editor
validates type and clamps numbers.

### 存档体检 (health check)

Runs 20 invariant checks, e.g.:

* money above the safe ceiling, or cash ≠ cash-before
* day counter out of range
* quest marked success **and** failure
* solo **and** shared route flags both set
* good ending and bad ending flags both set
* gallery keys missing

"一键修复全部问题" repairs everything it found and reports the count.

### 画廊 / 成就 / 保险箱

Gallery unlock uses `gallery_keys.gz`; if it is missing the editor falls back to
the game folder's gallery sample/XML and finally to whatever the save already
contains. The vault/time-machine tab edits day, cash history and backup slots.

### Backgrounds and language

Day / night / tech themes; the choice is saved. Language switch is instant and
also saved. Both are cosmetic — no effect on writes.

---

## Recommended workflow

1. **Close the game** (or use the plugin for live changes).
2. Open the editor and pick the slot. Every write auto-backs up first; for an
   explicit snapshot use 保险箱/时间机器 → **立即备份**.
3. Choose solo or shared for all characters, then adjust individual branches on
   the task board.
4. Money: use the preset rather than typing 2 billion — the clamp protects you.
5. **写入存档**, then start the game and load the slot.
6. If anything looks wrong: **撤销未写入** (status bar) before writing, or
   **一键恢复原状** / 保险箱 → **还原选中备份** after writing. Backups are
   `*.bak_*` / `_一键修改器备份\` next to the save.

## Safety rules

* One writer at a time: don't write the save while the game is saving.
* The plugin is the safe way to change values mid-game; the editor is for
  offline bulk edits.
* Don't set money above 9,999,999 — the game stores it in a 32-bit int and
  multiplication can overflow.
* Route flags are mutually exclusive per character; the tools enforce it, but
  hand-editing the save can break it (the health check will catch it).

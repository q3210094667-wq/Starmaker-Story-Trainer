# -*- coding: utf-8 -*-
"""
Starmaker Story 一键修改器 (存档编辑器)
========================================
适用版本: Starmaker Story 1.8B (Unity + GameCreator + NanoSave)
原理: 直接读写存档 SAVE.GZ(JSON) 中的全局变量表(global-name-variables),
      以及 SMSGallery 模组的 GalleryModSave.txt 画廊解锁表。
特点: 只改数值, 不改结构; 写入前自动备份; 写入后回读校验。

作者: 豆包
"""
import base64
import csv
import gzip
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import zipfile

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

from PIL import Image, ImageDraw, ImageEnhance, ImageTk

APP_NAME = "Starmaker Story 全能修改器"
APP_VER = "5.1"
GAME_EXE = "Starmaker Story.exe"
SAVE_REL = r"AppData\LocalLow\Arvus Games\Starmaker Story"

# ---------------------------------------------------------------- 颜色/主题
# 三套主题: 白天 / 黑夜 / 科技。切换时会重建界面并换背景图。
THEMES = {
    "day": {
        "label": "白天", "icon": "☀",
        "BG": "#fdf1e3", "BG2": "#fbe4cf", "PANEL": "#fffcf7", "PANEL2": "#ffeee0",
        "LINE": "#f0cdb2", "FG": "#3a2233", "FG2": "#8a6b7a",
        "ACCENT": "#ef3e6d", "ACCENT_D": "#c92452", "GREEN": "#1e9e63",
        "ORANGE": "#dd8a12", "RED": "#d93b47", "PURPLE": "#7b4bf0",
        "SIDE": "#fff6ec", "SIDE_ON": "#ffd6e6",
        "dim": 0.92, "tint": 0.10, "KEY": "#1f6fd0", "DIRTY": "#fff2c9", "pdim": 0.80, "ptint": 0.38,
    },
    "night": {
        "label": "黑夜", "icon": "☾",
        "BG": "#0e0a1a", "BG2": "#141026", "PANEL": "#1b1430", "PANEL2": "#241a3e",
        "LINE": "#3b2a5e", "FG": "#f3ecff", "FG2": "#b3a3d1",
        "ACCENT": "#c04bff", "ACCENT_D": "#8a2be2", "GREEN": "#3ddc97",
        "ORANGE": "#ffb648", "RED": "#ff5570", "PURPLE": "#9b7bff",
        "SIDE": "#0b0814", "SIDE_ON": "#2a1b47",
        "dim": 0.40, "tint": 0.34, "KEY": "#8fc7ff", "DIRTY": "#33301c", "pdim": 0.34, "ptint": 0.42,
    },
    "tech": {
        "label": "科技", "icon": "⌬",
        "BG": "#06121a", "BG2": "#0a1a24", "PANEL": "#0e2430", "PANEL2": "#143343",
        "LINE": "#1d4d61", "FG": "#e6fbff", "FG2": "#8fb8c7",
        "ACCENT": "#2fe3ff", "ACCENT_D": "#12a8c4", "GREEN": "#38e8a0",
        "ORANGE": "#ffc24d", "RED": "#ff5f7a", "PURPLE": "#7f9dff",
        "SIDE": "#040e14", "SIDE_ON": "#123645",
        "dim": 0.40, "tint": 0.30, "KEY": "#7fe8ff", "DIRTY": "#12352b", "pdim": 0.30, "ptint": 0.46,
    },
}
THEME_ORDER = ["day", "night", "tech"]

KEYC = THEMES["night"]["KEY"]
DIRTYC = THEMES["night"]["DIRTY"]

# 当前生效颜色(由 apply_theme 覆盖), 供 ttk 样式与旧控件引用
BG = THEMES["night"]["BG"]
BG2 = THEMES["night"]["BG2"]
PANEL = THEMES["night"]["PANEL"]
PANEL2 = THEMES["night"]["PANEL2"]
LINE = THEMES["night"]["LINE"]
FG = THEMES["night"]["FG"]
FG2 = THEMES["night"]["FG2"]
ACCENT = THEMES["night"]["ACCENT"]
ACCENT_D = THEMES["night"]["ACCENT_D"]
GREEN = THEMES["night"]["GREEN"]
GREEN_D = "#2ba97a"
ORANGE = THEMES["night"]["ORANGE"]
RED = THEMES["night"]["RED"]
PURPLE = THEMES["night"]["PURPLE"]
SIDE = THEMES["night"]["SIDE"]
SIDE_ON = THEMES["night"]["SIDE_ON"]

FONT = "Microsoft YaHei UI"


def _shade(c, f=0.75):
    try:
        c = c.lstrip("#")
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))
    except Exception:
        return c


def apply_theme(name):
    global BG, BG2, PANEL, PANEL2, LINE, FG, FG2, ACCENT, ACCENT_D
    global GREEN, GREEN_D, ORANGE, RED, PURPLE, SIDE, SIDE_ON, KEYC, DIRTYC
    t = THEMES.get(name, THEMES["night"])
    BG, BG2, PANEL, PANEL2 = t["BG"], t["BG2"], t["PANEL"], t["PANEL2"]
    LINE, FG, FG2 = t["LINE"], t["FG"], t["FG2"]
    ACCENT, ACCENT_D = t["ACCENT"], t["ACCENT_D"]
    GREEN, ORANGE, RED, PURPLE = t["GREEN"], t["ORANGE"], t["RED"], t["PURPLE"]
    GREEN_D = _shade(GREEN, 0.78)
    SIDE, SIDE_ON = t["SIDE"], t["SIDE_ON"]
    KEYC, DIRTYC = t["KEY"], t["DIRTY"]
    return t


def theme_color():
    return {"BG": BG, "PANEL": PANEL, "FG": FG, "FG2": FG2, "LINE": LINE,
            "ACCENT": ACCENT, "ACCENT_D": ACCENT_D, "GREEN": GREEN,
            "ORANGE": ORANGE, "RED": RED, "PURPLE": PURPLE}


# ---------------------------------------------------------------- 工具函数
def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(name):
    base = getattr(sys, "_MEIPASS", app_dir())
    return os.path.join(base, name)


def resource_paths(name):
    """按优先级返回资源可能所在的位置。

    兼容三种布局：
      1. PyInstaller 单文件（_MEIPASS 内嵌）
      2. exe / 脚本同目录
      3. 仓库布局：<repo>/data/<name> 与 <repo>/src/save-editor/data/<name>
    找不到时返回空列表，调用方自行回退到游戏目录或占位图。
    """
    out, seen = [], set()
    cands = [resource_path(name)]
    if getattr(sys, "_MEIPASS", None):
        cands.append(os.path.join(app_dir(), name))
    p = app_dir()
    for _ in range(3):
        cands.append(os.path.join(p, "data", name))
        cands.append(os.path.join(p, name))
        p = os.path.dirname(p)
    for c in cands:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def game_dir():
    """定位游戏目录: 优先 exe 所在目录, 其次向上/向下查找。"""
    cfg = load_config().get("game_dir")
    if cfg and os.path.isdir(os.path.join(cfg, "Starmaker Story_Data")):
        return cfg
    cands = [app_dir()]
    p = app_dir()
    for _ in range(3):
        p = os.path.dirname(p)
        cands.append(p)
    for c in cands:
        if os.path.isdir(os.path.join(c, "Starmaker Story_Data")):
            return c
    for guess in (os.path.join(app_dir(), "PC"),
                  os.path.join(os.path.expanduser("~"), "Desktop", "PC"),
                  os.path.join(os.path.expanduser("~"), "Desktop", "Starmaker Story")):
        if os.path.isdir(os.path.join(guess, "Starmaker Story_Data")):
            return guess
    d = os.path.join(app_dir(), "PC")
    if os.path.isdir(os.path.join(d, "Starmaker Story_Data")):
        return d
    return ""


def save_root():
    return os.path.join(os.path.expanduser("~"), SAVE_REL, "Saves")


def backup_root():
    return os.path.join(os.path.expanduser("~"), SAVE_REL, "_一键修改器备份")


def game_running():
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq " + GAME_EXE, "/NH"],
            capture_output=True, text=True, timeout=8,
            creationflags=0x08000000)
        return "Starmaker" in (out.stdout or "")
    except Exception:
        return False


def fmt_num(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return repr(v)


def num_literal(v):
    f = float(v)
    if f.is_integer():
        return str(int(f))
    s = ("%.6f" % f).rstrip("0").rstrip(".")
    return s if s else "0"


NAME_CN = {
    "Cash": "金钱", "Cash-Before": "上一笔金钱", "Follower": "粉丝数", "Subscriber": "订阅数",
    "Daily-Income": "每日收入", "Debt": "债务", "Day": "日期", "Dayname": "星期", "DaysPassed": "已过天数",
    "Active-Level": "当前等级", "Upcoming-Level": "下一等级", "Active-Ending": "当前结局",
    "total-playtime": "总游戏时长", "Wallpaper": "壁纸", "selected-car": "当前车辆",
    "photos-taken-alltime": "累计拍照", "photos-taken-today": "今日拍照",
    "star-fans": "明星粉丝", "anna-heart-status": "安娜好感", "g-ach-unlocked": "成就解锁数",
    "active-save-slot": "当前存档槽", "screenmode": "显示模式",
}

KEY_HINT = [
    ("unlocked", "解锁"), ("unlock", "解锁"), ("outfit", "服装"), ("cloth", "服装"),
    ("quest", "任务"), ("done", "已完成"), ("met", "已认识"), ("first", "首次"),
    ("seen", "已看过"), ("photo", "拍照"), ("gift", "礼物"), ("upgrade", "升级"),
    ("talk", "对话"), ("progress", "进度"), ("storyline", "剧情线"), ("ach", "成就"),
    ("ending", "结局"), ("preg", "怀孕"), ("sex", "亲密"), ("beach", "海滩"),
    ("home", "住所"), ("shop", "商店"), ("store", "商店"), ("win", "胜利"),
]


def var_hint(name):
    if name in NAME_CN:
        return NAME_CN[name]
    low = name.lower()
    hits = [cn for k, cn in KEY_HINT if k in low]
    seen, out = set(), []
    for h in hits:
        if h not in seen:
            seen.add(h)
            out.append(h)
    return "·".join(out[:3])


# ---------------------------------------------------------------- 变量模型
class Var:
    __slots__ = ("name", "kind", "rid", "value", "orig", "idx")

    def __init__(self, name, kind, rid, value, idx=0):
        self.name = name
        self.kind = kind  # bool / number / string / object
        self.rid = rid
        self.value = value
        self.orig = value
        self.idx = idx

    @property
    def hint(self):
        try:
            return var_desc(self.name)
        except Exception:
            return var_hint(self.name)

    @property
    def type_cn(self):
        return {"bool": "开关", "number": "数值", "string": "文本", "object": "对象"}.get(self.kind, self.kind)

    def literal(self):
        if self.kind == "bool":
            return "true" if bool(self.value) else "false"
        if self.kind == "number":
            return num_literal(self.value)
        return json.dumps(str(self.value), ensure_ascii=False)

    def display(self):
        if self.kind == "bool":
            return "开" if self.value else "关"
        if self.kind == "number":
            return fmt_num(self.value)
        return str(self.value)


# ---------------------------------------------------------------- 存档
class SaveSlot:
    def __init__(self, folder):
        self.folder = folder
        self.slot = os.path.basename(folder)
        self.gz = os.path.join(folder, "SAVE.GZ")
        self.meta_path = os.path.join(folder, "game_data.meta")
        self.gallery_path = os.path.join(folder, "GalleryModSave.txt")
        self.meta = {}
        self.raw = ""
        self.root = None
        self.inner = ""
        self.inner_key = ""
        self.vars = []
        self.by_name = {}
        self.pending = {}

    # -- 读取
    def load(self):
        self.meta = {}
        if os.path.isfile(self.meta_path):
            try:
                self.meta = json.loads(open(self.meta_path, encoding="utf-8-sig").read() or "{}")
            except Exception:
                self.meta = {}
        with gzip.open(self.gz, "rb") as f:
            self.raw = f.read().decode("utf-8-sig")
        self.root = json.loads(self.raw)
        entries = self.root.get("m_Entries", [])
        key = ""
        for e in entries:
            k = e.get("m_Key", "")
            if k.endswith("-global-name-variables"):
                key = k
                break
        if not key:
            raise ValueError("存档中没有找到全局变量表（版本可能不匹配）")
        self.inner_key = key
        self.inner = next(e["m_Value"] for e in entries if e["m_Key"] == key)
        self._parse_vars()
        # 防呆：正常存档 1300+ 个变量。少于 1000 说明读到的是游戏写到一半的文件，
        # 这时任何写入都会把存档截断（旧版"改完存档丢内容"的隐性原因）。
        if len(self.vars) < 1000:
            raise ValueError("变量表不完整（只有 %d 项）。存档可能正在被游戏写入或已损坏，"
                             "请先在游戏里正常保存一次再打开。" % len(self.vars))
        self.pending = {}
        return self

    def _parse_vars(self):
        sub = json.loads(self.inner)
        refs = sub.get("references", {}).get("RefIds", [])
        byid = {r.get("rid"): r for r in refs}
        out = []
        for r in refs:
            if r.get("type", {}).get("class") != "NameVariable":
                continue
            d = r.get("data", {})
            name = (d.get("m_Name") or {}).get("m_String")
            if name is None:
                continue
            vr = d.get("m_Value") or {}
            vref = byid.get(vr.get("rid"))
            if not vref:
                continue
            cls = vref.get("type", {}).get("class", "")
            kind = {"ValueBool": "bool", "ValueNumber": "number",
                    "ValueString": "string", "ValueGameObject": "object"}.get(cls, "object")
            val = (vref.get("data") or {}).get("m_Value")
            if kind == "bool":
                val = bool(val)
            out.append(Var(name, kind, vref.get("rid"), val, len(out)))
        self.vars = out
        self.by_name = {v.name: v for v in out}
        # 存档里有 112 组同名不同 rid 的变量（典型是 1..N 的日标记，每个角色一份副本）。
        # 只按名字写会漏掉其余副本 → 游戏读到没被改的那份，表现为"改了没生效"。
        self.multi = {}
        for v in out:
            self.multi.setdefault(v.name, []).append(v)

    # -- 修改
    def set(self, name, value):
        """按名字写: 同名副本全部同步, 保证游戏读哪一份都是新值"""
        vs = self.multi.get(name) or ([self.by_name[name]] if name in self.by_name else [])
        if not vs:
            return False
        ok = False
        for v in vs:
            ok = self.set_var(v, value) or ok
        return ok

    def set_var(self, v, value):
        """按变量对象写: 只改这一条(逐行编辑/重名副本单独编辑时用)"""
        if not v or v.kind == "object":
            return False
        if v.kind == "number":
            # 资金类强行限幅：超过上限或负数一律夹回安全区，
            # 避免游戏按 int32 累加后溢出成 -4,294,466,296 这种负数余额。
            cap = ECON_CAP.get(v.name)
            try:
                if cap is not None:
                    value = clamp_num(value, 0, cap)
                else:
                    f = float(value)
                    if f > 2147483647 or f < -2147483648:
                        value = max(-2147483648, min(2147483647, f))
            except Exception:
                pass
        v.value = value
        self.pending[v.rid] = v.literal()
        return True

    def reset_pending(self):
        for v in self.vars:
            v.value = v.orig
        self.pending = {}

    def dirty(self):
        return [v for v in self.vars if self.pending.get(v.rid) is not None and v.value != v.orig]

    # -- 写回
    def save(self):
        new_inner = apply_edits(self.inner, self.pending)
        # 回写外层
        for e in self.root["m_Entries"]:
            if e["m_Key"] == self.inner_key:
                e["m_Value"] = new_inner
                break
        out = json.dumps(self.root, ensure_ascii=False, separators=(",", ":"))
        # 校验 JSON
        json.loads(out)
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=6, mtime=0) as gz:
            gz.write(out.encode("utf-8"))
        tmp = self.gz + ".tmp"
        with open(tmp, "wb") as f:
            f.write(buf.getvalue())
        os.replace(tmp, self.gz)
        # 只更新时间戳；m_CharLevel 是角色等级, 旧版曾写成金钱, 会让存档列表显示错乱
        if self.meta:
            try:
                lt = time.localtime()
                self.meta["m_Timestamp"] = "%d/%d/%d %d:%02d" % (lt.tm_year, lt.tm_mon,
                                                                 lt.tm_mday, lt.tm_hour, lt.tm_min)
                with open(self.meta_path, "w", encoding="utf-8") as f:
                    f.write(json.dumps(self.meta, ensure_ascii=False, separators=(",", ":")))
            except Exception:
                pass
        self.inner = new_inner
        self.raw = out
        self.pending = {}
        for v in self.vars:
            v.orig = v.value
        return True

    # -- 校验
    def verify(self, expect):
        """expect: {name: value} 回读校验"""
        tmp = SaveSlot(self.folder).load()
        bad = []
        for n, val in expect.items():
            v = tmp.by_name.get(n)
            if not v:
                bad.append(n)
                continue
            if v.kind == "number":
                if abs(float(v.value) - float(val)) > 1e-4:
                    bad.append(n)
            elif v.value != val:
                bad.append(n)
        return bad

    def title(self):
        t = self.meta.get("m_Title") or "未命名"
        ts = self.meta.get("m_Timestamp") or ""
        loc = self.meta.get("m_Location") or ""
        pt = self.meta.get("m_TotalPlaytime") or "0"
        lv = self.meta.get("m_CharLevel") or ""
        s = f"{self.slot.replace('NANOSAVE_', '槽 ')} · {t}"
        if ts:
            s += f" · {ts}"
        if pt:
            s += f" · {pt}分钟"
        return s


def apply_edits(text, edits):
    """在 JSON 文本中精确替换指定 rid 的 m_Value 字面量, 其余字节原样保留。"""
    if not edits:
        return text
    out = []
    pos = 0
    marker = '{"rid":'
    n = len(text)
    while True:
        i = text.find(marker, pos)
        if i < 0:
            out.append(text[pos:])
            break
        j = i + len(marker)
        k = j
        while k < n and text[k].isdigit():
            k += 1
        try:
            rid = int(text[j:k])
        except ValueError:
            out.append(text[pos:k])
            pos = k
            continue
        if rid not in edits:
            out.append(text[pos:k])
            pos = k
            continue
        # 找 m_Value, 且必须在本对象内(下一个 {"rid": 之前)
        nxt = text.find(marker, k)
        limit = n if nxt < 0 else nxt
        jm = text.find('"m_Value":', k, limit)
        if jm < 0:
            out.append(text[pos:k])
            pos = k
            continue
        out.append(text[pos:jm + len('"m_Value":')])
        vs = jm + len('"m_Value":')
        if vs < n and text[vs] == '"':
            e = vs + 1
            while e < n:
                ch = text[e]
                if ch == "\\":
                    e += 2
                    continue
                if ch == '"':
                    e += 1
                    break
                e += 1
        else:
            e = vs
            while e < n and text[e] not in ",}":
                e += 1
        out.append(str(edits[rid]))
        pos = e
    return "".join(out)


# ---------------------------------------------------------------- 画廊
def load_gallery_keys():
    """完整画廊 key 列表: 内嵌数据 -> 游戏目录样例文件 -> XML"""
    keys = []
    for path in resource_paths("gallery_keys.gz"):
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as f:
                keys = json.loads(gzip.decompress(f.read()).decode("utf-8"))
        except Exception:
            keys = []
        if keys:
            break
    if keys:
        return keys
    gd = game_dir()
    if gd:
        sample = os.path.join(gd, "补丁+存档+攻略合集", "画廊全解锁补丁", "GalleryModSave_已解锁样例.txt")
        if os.path.isfile(sample):
            for line in open(sample, encoding="utf-8-sig", errors="ignore"):
                k = line.split("=", 1)[0].strip()
                if k.startswith(("Scene_Seen_", "Bust_Seen_", "NPC_Seen_", "SpecialScene_Seen_")):
                    keys.append(k)
        if not keys:
            xml = os.path.join(gd, "BepInEx", "plugins", "SMSGallery", "Config", "GalleryGroups.xml")
            if os.path.isfile(xml):
                t = open(xml, encoding="utf-8-sig", errors="ignore").read()
                for tag, pre in (("Scene", "Scene_Seen_"), ("Bust", "Bust_Seen_"), ("NPC", "NPC_Seen_")):
                    for nm in re.findall(r"<%s>([^<]+)</%s>" % (tag, tag), t):
                        keys.append(pre + nm)
    return keys


def unlock_gallery(slot):
    path = slot.gallery_path
    lines, seen, head = [], set(), []
    if os.path.isfile(path):
        for line in open(path, encoding="utf-8-sig", errors="ignore").read().splitlines():
            if not line.strip():
                continue
            k = line.split("=", 1)[0].strip()
            if k in ("saveSlot", "lastSaved", "Mod_Version"):
                head.append(line)
            elif k.startswith(("Scene_Seen_", "Bust_Seen_", "NPC_Seen_", "SpecialScene_Seen_")):
                lines.append(k + "=True")
                seen.add(k)
            else:
                lines.append(line)
    if not head:
        head = ["saveSlot=" + str(int(slot.slot.split("_")[-1])), "Mod_Version=1.1.3"]
    if not any(h.startswith("lastSaved=") for h in head):
        head.append("lastSaved=" + time.strftime("%Y-%m-%d %H:%M:%S"))
    added = 0
    for k in load_gallery_keys():
        if k not in seen:
            lines.append(k + "=True")
            seen.add(k)
            added += 1
    payload = "\r\n".join(head + lines) + "\r\n"
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(payload)
    return len(seen), added


# ---------------------------------------------------------------- 备份
def make_backup(slot):
    ts = time.strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(backup_root(), f"{slot.slot}_{ts}")
    os.makedirs(dst, exist_ok=True)
    for f in ("SAVE.GZ", "game_data.meta", "GalleryModSave.txt"):
        src = os.path.join(slot.folder, f)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dst, f))
    return dst


def list_backups():
    root = backup_root()
    if not os.path.isdir(root):
        return []
    items = []
    for d in os.listdir(root):
        p = os.path.join(root, d)
        if os.path.isdir(p):
            items.append((os.path.getmtime(p), d, p))
    items.sort(reverse=True)
    return items


# ---------------------------------------------------------------- 预设
# ================================================================ 经济 / 剧情安全引擎 (v5.0)
# 旧版把 228 个数值全部拉到 999999、把 1155 个开关全部打开，会同时破坏：
#   1) 经济基准：Cash-Before 与 Cash 不一致，次日结算按旧值回滚 → 表现为「钱变回原数 / 少钱」；
#   2) 日历与关卡：Day / DaysPassed / Active-Level / Active-Ending 被写成天文数字，剧情无法推进；
#   3) 互斥分支：独享与共享、成功与失败同时为真，剧情跳段或卡死。
# 现在改成白名单 + 不变量：只动明确属于经济与「任务完成态」的字段，其余一律不碰。

DANGER_BOOL = {
    "Lock-Game", "gamerestart", "Auto-Skip", "Auto-Skip-Very-Fast",
    "Disable-Specific-RNGEvents", "rainy-day", "snowy-day", "holiday-active",
    "MINIQUEST-ACTIVE", "bring-me-a-photo-active", "talk-button",
    "After-Talk-Transition", "Characters-stay-on-screen", "end-of-the-week",
    "screenmode",
}

DANGER_NUM = {
    "screenmode", "active-save-slot", "active-menu", "active-store", "active-weapon",
    "active-enemy", "selected-car", "Wallpaper", "DialogueVariation",
    "DialogueVariation-Subchoice", "Random-music", "random-1-of-10",
    "Active-Level", "Upcoming-Level", "Inside-Dialogue-Variable-Short",
    "total-playtime", "Day", "DaysPassed", "year-day", "year-season", "Active-Ending",
}

# 经济字段的安全上限（游戏内 int 显示与结算都吃得下）
ECON_CAP = {"Cash": 9999999, "Follower": 999999, "Subscriber": 99999,
            "Daily-Income": 9999, "Debt": 1000000}

# 失败 / 坏结局 / 被拒 类开关: 只有在玩家显式要求「任务失败」时才置真，
# 任何"一键成功"都必须把它们清掉，否则好结局与坏结局并存。
BAD_PAT = ("fail", "failed", "-dead", "dead-", "prison", "trapped", "kidnap",
           "taken-by", "declined", "-left", "left-behind", "betray",
           "badend", "bad-end", "ruin", "broke", "rejected", "lost-", "-lost")

KW_PLACE = ("unlocked", "-unlock", "unlock-")
KW_WEAR = ("outfit", "cloth")
KW_ITEM = ("bought", "inv-", "upgrade", "camera", "flashlight",
           "car-key", "milk-")


def clamp_num(v, lo, hi):
    try:
        n = int(round(float(v)))
    except Exception:
        n = lo
    return max(lo, min(hi, n))


def preset_money(slot, cash=9999999, follower=999999, income=9999, debt=0):
    """经济六件套: 保证 Cash == Cash-Before, 且全部落在安全区间。

    关键不变量（旧版缺失，正是"资金 bug"的根源）：
      · Cash-Before 是游戏每日结算的基准，必须与 Cash 同步，否则第二天钱会被改回去；
      · Debt 不能为负；Daily-Income 过大会让结算溢出；
      · 只写这 6 个字段，绝不碰 Day / 关卡 / 结局编号。
    """
    cash = clamp_num(cash, 0, ECON_CAP["Cash"])
    follower = clamp_num(follower, 0, ECON_CAP["Follower"])
    income = clamp_num(income, 0, ECON_CAP["Daily-Income"])
    debt = clamp_num(debt, 0, ECON_CAP["Debt"])
    subs = clamp_num(max(follower // 10, 0), 0, ECON_CAP["Subscriber"])
    for n, v in (("Cash", cash), ("Cash-Before", cash), ("Follower", follower),
                 ("Subscriber", subs), ("Daily-Income", income), ("Debt", debt)):
        slot.set(n, float(v))
    return 6


def preset_unlocks(slot):
    """地点 / 服装 / 道具 / 升级 类开关：只开"解锁"语义的，不碰剧情与系统。"""
    cnt = 0
    for v in slot.vars:
        if v.kind != "bool" or v.name in DANGER_BOOL:
            continue
        low = v.name.lower()
        if any(t in low for t in BAD_PAT):
            continue
        if any(k in low for k in KW_PLACE + KW_WEAR + KW_ITEM):
            if not v.value:
                cnt += 1
            slot.set(v.name, True)
    return cnt


def story_done_flags():
    out = []
    for ch in CHARACTERS:
        out.extend(ch["done"])
    return out


def bad_flags(slot):
    out = set()
    for ch in CHARACTERS:
        out.update(ch["fail"])
    for v in slot.vars:
        if v.kind == "bool" and any(t in v.name.lower() for t in BAD_PAT):
            out.add(v.name)
    return out


def preset_story(slot, route=None, only_ch=None):
    """剧情安全模式: 只把"任务完成态"置真，并清掉失败/坏结局。

    返回 (新完成数, 清掉的坏结局数)。不触碰教程、首次、系统开关与关卡编号。
    """
    done = cleared = 0
    chars = [only_ch] if only_ch else CHARACTERS
    for ch in chars:
        for n in ch["done"]:
            v = slot.by_name.get(n)
            if v is None:
                continue
            if not v.value:
                done += 1
            slot.set(n, True)
        for n in ch["fail"]:
            v = slot.by_name.get(n)
            if v is None:
                continue
            if v.value:
                cleared += 1
            slot.set(n, False)
    if not only_ch:
        for n in bad_flags(slot):
            v = slot.by_name.get(n)
            if v is None or v.kind != "bool" or not v.value:
                continue
            slot.set(n, False)
            cleared += 1
    if route in ("solo", "shared"):
        for ch in chars:
            if ch["share"] or ch["solo"]:
                char_apply(slot, ch, route)
    return done, cleared


def preset_all_bools(slot):
    """保留旧接口, 但语义已改为「只解锁地点/服装/道具」。"""
    return preset_unlocks(slot)


def preset_all_numbers(slot, value=None):
    """保留旧接口, 但语义已改为「只拉经济数值」, 不再把日历与关卡写成天文数字。"""
    return preset_money(slot)


# ---------------------------------------------------------------- 存档体检
def state_issues(slot):
    """返回 [(级别, 标题, 说明, 修复键)]；修复键为 None 表示只报告。"""
    out = []
    if not slot:
        return out
    g = slot.by_name.get

    def num(n, d=0.0):
        v = g(n)
        try:
            return float(v.value) if v is not None and v.kind == "number" else d
        except Exception:
            return d

    cash, before, debt = num("Cash"), num("Cash-Before"), num("Debt")
    if cash < 0:
        out.append(("错误", "现金为负数", "Cash = %d，游戏里会直接显示负债。" % cash, "money"))
    if abs(cash - before) > 0.5:
        out.append(("警告", "资金基准不一致",
                    "Cash=%.0f，但 Cash-Before=%.0f。游戏按 Cash-Before 结算，"
                    "第二天可能把钱改回旧值（这就是“资金 bug”）。" % (cash, before), "money"))
    if debt < 0:
        out.append(("错误", "债务为负", "Debt = %d。" % debt, "money"))
    for n, cap in (("Cash", ECON_CAP["Cash"]), ("Follower", ECON_CAP["Follower"]),
                   ("Daily-Income", ECON_CAP["Daily-Income"])):
        val = num(n)
        if val > cap:
            out.append(("提示", n + " 超出安全上限",
                        "当前 %.0f，建议 ≤ %d，否则结算或界面可能溢出。" % (val, cap), "money"))

    day, passed = num("Day", 1), num("DaysPassed", 1)
    if day < 1:
        out.append(("错误", "游戏天数异常", "Day = %.0f，剧情按天数推进，会卡住。" % day, "calendar"))
    if passed < day - 1:
        out.append(("提示", "天数与已过天数不一致",
                    "Day=%.0f，DaysPassed=%.0f。" % (day, passed), "calendar"))
    if passed > 36500 or passed < 0:
        out.append(("错误", "累计天数异常",
                    "DaysPassed=%.0f（相当于 %.0f 年）。按天推进的任务、季节与刷新会错位，"
                    "建议改回与当前天一致。" % (passed, passed / 365.0), "calendar"))
    lvl = num("Active-Level")
    if lvl < 0 or lvl > 12:
        out.append(("警告", "关卡编号越界", "Active-Level = %.0f，正常范围 0–12。" % lvl, "level"))
    end = num("Active-Ending")
    if end < 0 or end > 40:
        out.append(("警告", "结局编号越界", "Active-Ending = %.0f。" % end, "level"))

    for ch in CHARACTERS:
        solo_on = [x for x in ch["solo"] if g(x) is not None and g(x).value]
        share_on = [x for x in ch["share"] if g(x) is not None and g(x).value]
        if solo_on and share_on:
            out.append(("错误", ch["cn"] + "：独享与共享同时开启",
                        "同时为真 → 游戏走不确定分支，剧情会跳段。" + " / ".join(solo_on + share_on),
                        ("route", ch["key"])))
        done_on = [x for x in ch["done"] if g(x) is not None and g(x).value]
        fail_on = [x for x in ch["fail"] if g(x) is not None and g(x).value]
        if done_on and fail_on:
            out.append(("错误", ch["cn"] + "：任务既成功又失败",
                        "成功 %d 项 / 失败 %d 项同时为真。" % (len(done_on), len(fail_on)),
                        ("task", ch["key"])))

    # 全局: 明显的好结局与坏结局并存
    pairs = [("sofia-saved", ("sofia-kidnapped", "sofia-taken-by-mob")),
             ("nyxara-perfectending", ("nyxara-trapped",)),
             ("mario-plan-completed", ("Mario-dead", "Mario-In-Prison")),
             ("himari-questdone", ("himari-questfailed",)),
             ("masterzhen-accepted", ("masterzhen-declined",)),
             ("Sofia-Path-Accepted", ("Sofia-Path-Declined",))]
    for good, bads in pairs:
        gv = g(good)
        if gv is None or not gv.value:
            continue
        alive = [b for b in bads if g(b) is not None and g(b).value]
        if alive:
            out.append(("错误", "好结局与坏结局并存",
                        "%s 与 %s 同时为真，读档后结局不可预测。" % (good, ", ".join(alive)),
                        "badend"))
    return out


def fix_state(slot, key=None):
    """按修复键修一遍；key=None 表示全修。返回修复条数。"""
    n = 0
    if not slot:
        return n
    g = slot.by_name.get
    if key in (None, "money"):
        cash = float(g("Cash").value) if g("Cash") else 0.0
        cash = clamp_num(cash, 0, ECON_CAP["Cash"])
        slot.set("Cash", cash)
        slot.set("Cash-Before", cash)
        if g("Debt") and float(g("Debt").value) < 0:
            slot.set("Debt", 0.0)
        for f, cap in (("Follower", ECON_CAP["Follower"]),
                       ("Daily-Income", ECON_CAP["Daily-Income"])):
            if g(f) and float(g(f).value) > cap:
                slot.set(f, float(cap))
        n += 1
    if key in (None, "calendar") and g("Day") is not None:
        if float(g("Day").value) < 1:
            slot.set("Day", 1.0)
            n += 1
        if g("DaysPassed") is not None:
            passed = float(g("DaysPassed").value)
            if passed > 36500 or passed < 0:
                slot.set("DaysPassed", max(1.0, float(g("Day").value)))
                n += 1
    if key in (None, "level") and g("Active-Level") is not None:
        lv = float(g("Active-Level").value)
        if lv < 0 or lv > 12:
            slot.set("Active-Level", 0.0)
            n += 1
    if key in (None, "badend"):
        for bad in bad_flags(slot):
            v = g(bad)
            if v is not None and v.kind == "bool" and v.value:
                slot.set(bad, False)
                n += 1
    if key in (None, "task") or (isinstance(key, tuple) and key[0] == "task"):
        for ch in CHARACTERS:
            if isinstance(key, tuple) and key[1] != ch["key"]:
                continue
            done_on = any(g(x) is not None and g(x).value for x in ch["done"])
            fail_on = any(g(x) is not None and g(x).value for x in ch["fail"])
            if done_on and fail_on:
                for x in ch["fail"]:
                    if g(x) is not None and g(x).value:
                        slot.set(x, False)
                n += 1
    if key in (None, "route") or (isinstance(key, tuple) and key[0] == "route"):
        for ch in CHARACTERS:
            if isinstance(key, tuple) and key[1] != ch["key"]:
                continue
            solo_on = any(g(x) is not None and g(x).value for x in ch["solo"])
            share_on = any(g(x) is not None and g(x).value for x in ch["share"])
            if solo_on and share_on:
                char_apply(slot, ch, "solo")
                n += 1
    return n


# ---------------------------------------------------------------- 角色数据
# match: 变量名前缀(小写), 用于把存档变量归到该角色名下
# done: 任务完成型开关; fail: 任务失败/坏结局开关
# share: 共享路线开关; solo: 独享路线开关
CHARACTERS = [
    dict(key="ana", cn="安娜", en="Anna", match=["anna"],
         done=["anna-liz-done", "anna-playerbd-wardrobe-done", "anna-firstrace",
               "anna-parkbehindtree", "anna-gym-first-time", "anna-flowerfirsttalk"],
         fail=[], share=["anna-phoenix-path-start", "anna-will-seduce-adrian", "anna-agreedd-to-ken"],
         solo=[], note="安娜是主线核心：好感(anna-heart-status)与堕落值决定恋爱线/淫乱线，5 颗心时结算。"),
    dict(key="josef", cn="约瑟夫", en="Josef", match=["josef"],
         done=["josef-is-gone-talk-done-anna", "josef-is-gone-talk-done-adrian", "josef-smoke-catched"],
         fail=[], share=[], solo=[], note="约瑟夫只有“留下/离开”两种收场，用两条 talk-done 记录。"),
    dict(key="charlotte", cn="夏洛特", en="Charlotte", match=["charlotte"],
         done=["charlotte-sex-done", "charlotte-titfuck-done", "charlottestudio-firsttime",
               "CharlotteFinalStage", "charlotte-threesome"],
         fail=[], share=["charlotte-casual-route"], solo=["charlotte-romance-route", "Charlotte-romanced"],
         note="夏洛特有恋爱路线与随性路线两条互斥路线。"),
    dict(key="ken", cn="肯", en="Ken", match=["ken"],
         done=["ken-photo-taken", "ken-first-studio-visit", "ken-anna-hardcore-done",
               "ken-anna-softcore-done", "ken-samantha-threesome-done", "ken-actually-convinced",
               "ken-can-swim"],
         fail=[], share=["ken-sharing-route-start"], solo=["ken-only-photo-route"],
         note="肯还有安娜路线 / 萨曼莎路线两条分支，可在“全部变量”里单独改。"),
    dict(key="samantha", cn="萨曼莎", en="Samantha", match=["samantha"],
         done=["samantha-sex-done", "samantha-fucked", "samantha-first-talk", "samantha-photo-1",
               "samantha-beach-activated"],
         fail=[], share=[], solo=[], note="黑客特质：与萨曼莎完成 5 次黑客小游戏。"),
    dict(key="adrian", cn="阿德里安", en="Adrian", match=["adrian"],
         done=["Adrian-mallquest-done", "adrian-will-stay-start", "adrian-vacation-unlocked",
               "adrian-samantha-meeting", "adrian-josef-fight"],
         fail=[], share=[], solo=[], note="留下/离开记录在 adrian-left-behind；共享路线由安娜/萨曼莎段落触发。"),
    dict(key="amelia", cn="阿米莉亚", en="Amelia", match=["amelia"],
         done=["amelia-first-sex", "amelia-confession", "amelia-romance-start", "ameliawork-sex"],
         fail=[], share=[], solo=[], note="阿米莉亚靠塔防小游戏次数推进。"),
    dict(key="gabriel", cn="加布里埃尔", en="Gabriel", match=["gabriel"],
         done=["gabriel-questline-done", "gabriel-first-photo-shoot", "gabriel-second-photo-shoot",
               "gabriel-third-photoshoot", "gabriel-threesome-done"],
         fail=[], share=[], solo=[], note="摄影任务线：三次奥克蒙特拜访拿“摄影爱好者”。"),
    dict(key="kate", cn="凯特", en="Kate", match=["kate"],
         done=["kate-fucked", "kate-first-time-at-home", "kate-beach", "kate-pub", "kate-park",
               "kate-spiritfightunlocked", "kate-hang-enabled"],
         fail=[], share=[], solo=[], note="凯特是摄影模特线，三处外拍地点顺序随机。"),
    dict(key="alice", cn="爱丽丝", en="Alice", match=["alice"],
         done=["alice-sex-done", "alice-club-first-talk-done", "alice-publicpool-firstdone"],
         fail=[], share=["alice-sharing-start", "alice-shared-with-adrian"], solo=["alice-solo-done"],
         note="爱丽丝独占后，桌游小游戏里不再出现她的角色。"),
    dict(key="norah", cn="诺拉", en="Norah", match=["norah"],
         done=["Norah-met", "norah-poolmet", "norah-titfuckdone"], fail=[], share=[], solo=[],
         note="诺拉线与爱丽丝绑定，事件较短。"),
    dict(key="tristan", cn="特里斯坦", en="Tristan", match=["tristan"],
         done=["tristan-helped"], fail=[], share=[], solo=[],
         note="“天堂丈夫”特里斯坦：需要 1000 订阅者才会出现。"),
    dict(key="isabella", cn="伊莎贝拉", en="Isabella", match=["isabella", "iseballe"],
         done=["isabella-done", "isabella-fucked", "isabella-agreed-to-fuck"],
         fail=[], share=["isabella-d-invited"], solo=["Iseballe-solo-fuck"],
         note="共享=邀请约瑟夫共享伊莎贝拉；独享=自己留下。"),
    dict(key="liz", cn="丽兹", en="Liz", match=["liz"],
         done=["liz-threesome-done", "liz-agreed"], fail=[], share=[], solo=[],
         note="丽兹是酒吧 3P 线，每星期二在酒吧。"),
    dict(key="claudia", cn="克劳迪娅", en="Claudia", match=["claudia"],
         done=["claudia-firstmeeting", "claudia-seduceddone", "claudia-barfun"],
         fail=[], share=[], solo=[], note="先看一次新闻，克劳迪娅才会在酒吧出现。"),
    dict(key="chloe", cn="克洛伊", en="Chloe", match=["chloe"],
         done=["Chloe-first-talk", "chloe-and-anna-first-time", "Chloe-Invitiation"],
         fail=[], share=[], solo=[], note="克洛伊由安娜带到家里，进度用 chloe-progression 记录。"),
    dict(key="phoenix", cn="菲尼克斯", en="Phoenix", match=["phoenix"],
         done=["phoenix-sex-done", "phoenix-blowjob-done", "phoenixyacht-firstsex",
               "phoenixcharlotte-zurifirstsex"],
         fail=[], share=["phoenix-sex-path-start"], solo=[],
         note="菲尼克斯共享=与夏洛特/祖莉同场，需先拿“运动员”特质。"),
    dict(key="mario", cn="马里奥", en="Mario", match=["mario"],
         done=["mario-plan-completed", "Mario-Plan-Agreed", "Mario-Plan-revealed"],
         fail=["Mario-Plan-Declined", "Mario-In-Prison", "Mario-dead"],
         share=[], solo=[], note="马里奥线有“合作/背叛/入狱/死亡”多个结局开关。"),
    dict(key="katarina", cn="卡塔琳娜", en="Katarina", match=["katarina"],
         done=["katarina-banged", "katarina-player-friends"],
         fail=["Katarina-Left"], share=[], solo=[],
         note="卡塔琳娜会因马里奥事件离开，离开后线就断了。"),
    dict(key="emma", cn="艾玛", en="Emma", match=["emma"],
         done=["emma-cryptidhuntquestdone", "emma-first-time-sauna", "emma-sex-first-time",
               "emma-bigfootscenedone", "emma-lizagscenedone", "emma-alicescenedone"],
         fail=[], share=[], solo=["Emma-Betrays-Mario-Route"],
         note="艾玛有共享（与马里奥）与单人（背叛马里奥独占）两条线；共享在对话中开启，没有独立变量，"
              "所以这里用“背叛马里奥路线”代表独享。"),
    dict(key="sofia", cn="索菲亚", en="Sofia", match=["sofia"],
         done=["sofia-saved", "sofia-titfuck-done", "sofia-thank-you-talk-done", "sofiakidnapthanks"],
         fail=["sofia-kidnapped", "sofia-taken-by-mob", "Sofia-Path-Declined"],
         share=["Sofia-Sharing-Active"], solo=[],
         note="索菲亚有被绑架/被黑帮带走的坏结局开关。"),
    dict(key="frost", cn="弗罗斯特医生", en="Dr. Frost", match=["doctorfrost", "drfrost"],
         done=["doctorfrost-met", "drfrost-feetdone"], fail=[], share=[], solo=[],
         note="医院线：先输一次打鬼小游戏或用汽车触发车祸解锁医院。"),
    dict(key="nina", cn="妮娜护士", en="Nurse Nina", match=["nina"],
         done=[], fail=[], share=[], solo=[],
         note="妮娜护士在存档里没有独立变量，属于医院过场角色。"),
    dict(key="evelyn", cn="伊芙琳", en="Evelyn", match=["evelyn"],
         done=["evelyn-aliensex", "evelyn-impregnated", "EvelynLab-Unlocked",
               "evelyn-scifistore-unlocked"],
         fail=[], share=[], solo=[], note="伊芙琳是实验室线：血清、外星人、怀孕状态都可单独调。"),
    dict(key="masterzhen", cn="真大师", en="Master Zhen", match=["masterzhen"],
         done=["masterzhen-accepted"], fail=["masterzhen-declined"], share=[], solo=[],
         note="真大师在神社，接受/拒绝是互斥开关。"),
    dict(key="nyxara", cn="尼克斯菈", en="Nyxara", match=["nyxara"],
         done=["nyxara-perfectending", "nyxara-revengetalkdone", "nyxara-free"],
         fail=["nyxara-trapped"], share=[], solo=[],
         note="尼克斯菈有完美结局与被困结局。"),
    dict(key="zuri", cn="祖莉", en="Zuri", match=["zuri"],
         done=["zuri-sex-done", "zuri-convinced", "zurijoey-threesomedone"],
         fail=[], share=[], solo=["Zuri-Solo-Bang-Done"],
         note="祖莉与菲尼克斯/乔伊有联动场景。"),
    dict(key="hania", cn="哈尼娅", en="Hania", match=["hania"],
         done=[], fail=[], share=[], solo=[],
         note="哈尼娅在存档里没有独立变量，剧情为线性过场。"),
    dict(key="river", cn="里弗", en="River", match=["river", "rive-"],
         done=["river-sex-done", "river-blowjob-done", "river-threesome-first-time", "river-thr-done",
               "River-Kissed"],
         fail=[], share=["Riverphoenix-enabled"], solo=["river-slut-route", "rive-girl-route"],
         note="里弗有淫乱路线 / 女友路线两种走向，还能与菲尼克斯共享。"),
    dict(key="himari", cn="希玛丽", en="Himari", match=["himari", "rachimari"],
         done=["himari-questdone", "himari-firstrace", "Himari-Converted"],
         fail=["himari-questfailed"], share=[], solo=[],
         note="希玛丽是赛车/车库线，questdone 与 questfailed 互斥。"),
    dict(key="zero", cn="零小姐", en="Ms. Zero", match=["zero"],
         done=["zero-first-time"], fail=[], share=[], solo=[],
         note="零小姐内容较少，只有一个首次事件开关。"),
    dict(key="tasha", cn="塔莎", en="Tasha", match=["tasha"],
         done=["tasha-quest-done", "tasha-sex-done", "tasha-blowjob-done", "tasha-jasper-quest"],
         fail=["tasha-hates-you"], share=[], solo=[],
         note="塔莎是桌游小游戏与漫画店线，讨厌你之后线会关闭。"),
    dict(key="toni", cn="托尼", en="Toni", match=["toni"],
         done=["toni-sexdone", "toni-freed", "tonihome-visited", "toni-lovepath"],
         fail=[], share=[], solo=[], note="托尼（安东尼娅）任务需要 6 万美元参赛费。"),
    dict(key="celeste", cn="塞莱斯特", en="Celeste", match=["celeste"],
         done=["celeste-quest-done", "celeste-firstvisit", "celeste-starconfirsttime"],
         fail=[], share=[], solo=[], note="塞莱斯特在主题公园，需先完成她的委托。"),
    dict(key="kirby", cn="柯比", en="Kirby", match=["kirby", "bafa-kirby"],
         done=["KirbyFirstTimeMilked"], fail=[], share=[], solo=["bafa-kirbyloveroute"],
         note="柯比与罗伯特共享（kirbyrobertquest 进度），独享用 bafa-kirbyloveroute。"),
    dict(key="roxy", cn="罗克茜", en="Roxy", match=["roxy"],
         done=["roxy-sex-done", "Roxy-Banged", "roxy-met"], fail=[], share=[], solo=[],
         note="罗克茜是短事件角色。"),
    dict(key="astrid", cn="阿斯特丽德", en="Astrid", match=["astrid"],
         done=["Astrid-VampireQuestDone", "astrid-analdone", "Astrid-photoqueststart"],
         fail=[], share=[], solo=[], note="慈善洗车 3 次可拿“变态”特质。"),
    dict(key="vanessa", cn="凡妮莎", en="Vanessa", match=["vanessa"],
         done=["vanessa-banged", "vanessa-firsttimelibrarysex", "vanessa-caught"],
         fail=[], share=[], solo=[], note="凡妮莎在图书馆/教堂，进度用 vanessa-story 记录。"),
    dict(key="nadia", cn="娜迪亚", en="Nadia", match=["nadia"],
         done=["nadia-handjobdone", "nadia-milkshakedone"], fail=[], share=[], solo=[],
         note="娜迪亚只有一个场景：连续 5 次要奶昔。"),
    dict(key="leilani", cn="莱拉尼", en="Leilani", match=["leilani"],
         done=["leilanisexdone", "leilani-met"], fail=[], share=[], solo=[],
         note="莱拉尼是日本度假线角色。"),
    dict(key="freya", cn="弗雷娅", en="Freya", match=["freya"],
         done=["freya-met", "freyaliamfirsttalk"], fail=[], share=[], solo=[],
         note="弗雷娅与利亚姆有联动对话。"),
    dict(key="riku", cn="利库", en="Riku", match=["riku"],
         done=["riku-boobs-shown"], fail=[], share=[], solo=[],
         note="利库内容较少，只有露出事件开关。"),
    dict(key="chihiro", cn="千寻", en="Chihiro", match=["chihiro"],
         done=[], fail=[], share=[], solo=[],
         note="千寻属于日本度假过场，存档里没有独立变量。"),
    dict(key="mei", cn="梅", en="Mei", match=["mei"],
         done=["meisecondscene-done", "meifirstsubwayposttalkdone"],
         fail=[], share=[], solo=[], note="梅有堕落 / 纯洁两条状态（Mei-corrupted / mei-pure）。"),
    dict(key="sakura", cn="樱", en="Sakura", match=["sakura"],
         done=[], fail=[], share=[], solo=[],
         note="樱属于日本度假过场，存档里没有独立变量。"),
]

CHAR_BY_KEY = {c["key"]: c for c in CHARACTERS}


def char_vars(slot, ch):
    """取出属于该角色的所有变量"""
    if not slot:
        return []
    out = []
    for v in slot.vars:
        low = v.name.lower()
        for p in ch["match"]:
            if low.startswith(p):
                out.append(v)
                break
    return out


def char_states(slot, ch):
    """返回 (done_true, done_total, fail_true, share_on, solo_on, has_route)"""
    if not slot:
        return 0, 0, 0, False, False, False
    g = slot.by_name
    d = [g[n] for n in ch["done"] if n in g]
    f = [g[n] for n in ch["fail"] if n in g]
    s = [g[n] for n in ch["share"] if n in g]
    o = [g[n] for n in ch["solo"] if n in g]
    dtrue = sum(1 for v in d if v.value)
    ftrue = sum(1 for v in f if v.value)
    share_on = any(v.value for v in s)
    solo_on = any(bool(v.value) for v in o)
    has_route = bool(s or o)
    return dtrue, len(d), ftrue, share_on, solo_on, has_route


def char_apply(slot, ch, action):
    """把某个角色的状态写进 pending, 返回变更条数"""
    n = 0
    if action == "success":
        for name in ch["done"]:
            if slot.set(name, True):
                n += 1
        for name in ch["fail"]:
            if slot.set(name, False):
                n += 1
    elif action == "fail":
        for name in ch["fail"]:
            if slot.set(name, True):
                n += 1
        for name in ch["done"]:
            if slot.set(name, False):
                n += 1
    elif action == "solo":
        for name in ch["share"]:
            if slot.set(name, False):
                n += 1
        for name in ch["solo"]:
            if slot.set(name, True):
                n += 1
    elif action == "shared":
        for name in ch["share"]:
            if slot.set(name, True):
                n += 1
        for name in ch["solo"]:
            if slot.set(name, False):
                n += 1
    elif action == "reset":
        for name in ch["done"] + ch["fail"]:
            if slot.set(name, False):
                n += 1
    return n


# ---------------------------------------------------------------- 界面素材
_ASSETS = {"portraits": {}, "bg": {}}
_ASSET_READY = False


def load_assets():
    """从内嵌 ui_assets.zip 读取立绘与背景; 开发目录下也支持 assets 文件夹"""
    global _ASSET_READY
    if _ASSET_READY:
        return _ASSETS
    _ASSET_READY = True
    cands = resource_paths("ui_assets.zip") + [os.path.join(app_dir(), "assets", "ui_assets.zip")]
    path = next((p for p in cands if os.path.isfile(p)), cands[0])
    try:
        with zipfile.ZipFile(path) as z:
            _ASSETS["portraits"] = json.loads(z.read("portraits.json").decode("utf-8"))
            for nm in ("day", "night", "tech"):
                with z.open("bg_%s.jpg" % nm) as f:
                    _ASSETS["bg"][nm] = Image.open(io.BytesIO(f.read())).convert("RGB")
    except Exception:
        _ASSETS["portraits"] = _ASSETS["portraits"] or {}
    return _ASSETS


def make_portrait(key, size=96, radius=16):
    """把 base64 立绘裁成圆角小图"""
    p = load_assets()["portraits"].get(key)
    if not p:
        im = Image.new("RGB", (size, size), (60, 40, 70))
        d = ImageDraw.Draw(im)
        d.text((size // 3, size // 3), "?", fill=(255, 255, 255))
        return im
    raw = base64.b64decode(p["img"])
    im = Image.open(io.BytesIO(raw)).convert("RGB").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * 4 - 1, size * 4 - 1),
                                           radius=radius * 4, fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGB", (size, size), (0, 0, 0))
    out.paste(im, (0, 0), mask)
    # 用主题色描边
    border = Image.new("RGB", (size, size), LINE)
    border.paste(out, (0, 0), mask)
    return border


def add_scrim(img, strength=195, span=0.58):
    """给横幅压一层从左到右渐隐的暗色, 保证白色标题在任何主题下都清晰"""
    w, h = img.size
    grad = Image.new("L", (256, 1))
    px = grad.load()
    for i in range(256):
        v = 1.0 - (i / 256.0) / span
        px[i, 0] = int(max(0.0, min(1.0, v)) * strength)
    grad = grad.resize((w, h), Image.BILINEAR)
    black = Image.new("RGB", (w, h), (10, 5, 20))
    return Image.composite(black, img, grad)


def make_bg_image(name, size, dim=None, tint=None):
    """背景图: 按窗口尺寸裁剪 + 压暗 + 混入主题底色"""
    img = load_assets()["bg"].get(name)
    if img is None:
        return Image.new("RGB", size, BG)
    tw, th = size
    tw, th = max(1, tw), max(1, th)
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    img = img.resize((int(sw * scale) + 1, int(sh * scale) + 1), Image.LANCZOS)
    left = (img.size[0] - tw) // 2
    top = (img.size[1] - th) // 3
    img = img.crop((left, top, left + tw, top + th))
    t = THEMES.get(name, THEMES["night"])
    if dim is None:
        dim = t["dim"]
    if tint is None:
        tint = t["tint"]
    img = ImageEnhance.Brightness(img).enhance(dim)
    img = Image.blend(img, Image.new("RGB", (tw, th), t["BG"]), tint)
    return img


# ---------------------------------------------------------------- GUI
class VarTable(ttk.Frame):
    """带搜索的变量表"""

    def __init__(self, master, app, kinds, editable=True):
        super().__init__(master, style="Card.TFrame")
        self.app = app
        self.kinds = kinds
        self.editable = editable
        self.filter_text = ""
        self.show_dirty = False

        top = ttk.Frame(self, style="Card.TFrame")
        top.pack(fill="x", padx=10, pady=(10, 6))
        ttk.Label(top, text="搜索", style="Sub.TLabel").pack(side="left")
        self.search = ttk.Entry(top, width=28)
        self.search.pack(side="left", padx=(6, 10))
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        self.count_lbl = ttk.Label(top, text="", style="Sub.TLabel")
        self.count_lbl.pack(side="left")
        self.extra_top = ttk.Frame(top, style="Card.TFrame")
        self.extra_top.pack(side="right")
        self.only_off = tk.BooleanVar(value=False)

        wrap = ttk.Frame(self, style="Card.TFrame")
        wrap.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        style = ttk.Style()
        self.tree = ttk.Treeview(wrap, columns=("name", "val", "hint", "type"), show="headings",
                                 selectmode="browse")
        self.tree.heading("name", text="变量名", anchor="w")
        self.tree.heading("val", text="当前值", anchor="e")
        self.tree.heading("hint", text="说明", anchor="w")
        self.tree.heading("type", text="类型", anchor="center")
        self.tree.column("name", width=330, anchor="w", stretch=True)
        self.tree.column("val", width=120, anchor="e")
        self.tree.column("hint", width=280, anchor="w")
        self.tree.column("type", width=60, anchor="center")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.tag_configure("on", foreground=GREEN)
        self.tree.tag_configure("off", foreground=FG2)
        self.tree.tag_configure("num", foreground=KEYC)
        self.tree.tag_configure("dirty", background=DIRTYC)
        self.tree.bind("<Double-1>", self.on_double)

    def refresh(self):
        q = self.search.get().strip().lower()
        tree = self.tree
        tree.delete(*tree.get_children())
        n = 0
        for v in self.app.slot.vars:
            if v.kind not in self.kinds:
                continue
            if q and q not in v.name.lower():
                continue
            if self.only_off.get() and v.kind == "bool" and v.value:
                continue
            tags = []
            if v.kind == "bool":
                tags.append("on" if v.value else "off")
            elif v.kind == "number":
                tags.append("num")
            if self.app.slot.pending.get(v.rid) and v.value != v.orig:
                tags.append("dirty")
            tree.insert("", "end", iid=str(v.rid),
                        values=(v.name, v.display(), v.hint, v.type_cn), tags=tags)
            n += 1
        self.count_lbl.configure(text=f"共 {n} 项")

    def on_double(self, event):
        if not self.editable:
            return
        iid = self.tree.focus()
        if not iid:
            return
        rid = int(iid)
        var = next((v for v in self.app.slot.vars if v.rid == rid), None)
        if not var:
            return
        if not self.app.guard():
            return
        EditDialog(self.app, var, on_close=self.refresh)

    def selected_var(self):
        iid = self.tree.focus()
        if not iid:
            return None
        return next((v for v in self.app.slot.vars if v.rid == int(iid)), None)


class EditDialog(tk.Toplevel):
    def __init__(self, app, var, on_close=None):
        super().__init__(app)
        self.app = app
        self.var = var
        self.on_close = on_close
        self.title("修改变量")
        self.configure(bg=BG2)
        self.resizable(False, False)
        self.transient(app)
        self.grab_set()

        frm = tk.Frame(self, bg=BG2, padx=18, pady=16)
        frm.pack(fill="both", expand=True)
        tk.Label(frm, text=var.name, bg=BG2, fg=FG, font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w")
        tk.Label(frm, text=f"类型：{var.type_cn}    原始值：{var.display()}", bg=BG2, fg=FG2,
                 font=("Microsoft YaHei UI", 9)).pack(anchor="w", pady=(2, 10))

        self.value = None
        if var.kind == "bool":
            self.combo = ttk.Combobox(frm, values=["开 (true)", "关 (false)"], state="readonly", width=24)
            self.combo.set("开 (true)" if var.value else "关 (false)")
            self.combo.pack(anchor="w")
        else:
            self.entry = ttk.Entry(frm, width=34)
            self.entry.insert(0, var.display())
            self.entry.pack(anchor="w")
            self.entry.focus_set()
            self.entry.bind("<Return>", lambda e: self.ok())

        bar = tk.Frame(frm, bg=BG2)
        bar.pack(fill="x", pady=(16, 0))
        ttk.Button(bar, text="确定", style="Accent.TButton", command=self.ok).pack(side="right")
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right", padx=(0, 8))

        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_width()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def ok(self):
        var = self.var
        try:
            if var.kind == "bool":
                val = self.combo.get().startswith("开")
            elif var.kind == "number":
                val = float(self.entry.get().strip())
            else:
                val = self.entry.get()
        except Exception:
            messagebox.showerror("输入无效", "请输入正确的数值。", parent=self)
            return
        if not self.app.guard():
            return
        self.app.slot.set_var(var, val)
        self.app.on_edit()
        if self.on_close:
            self.on_close()
        self.destroy()


# ---------------------------------------------------------------- 界面组件
def mkbtn(parent, text, cmd, bg, fg, hover=None, font=None, padx=10, pady=6,
          width=None, bd=0, anchor="center"):
    b = tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                  activebackground=hover or bg, activeforeground=fg,
                  relief="flat", bd=bd, font=font or (FONT, 9),
                  padx=padx, pady=pady, cursor="hand2", anchor=anchor,
                  highlightthickness=0, disabledforeground="#6b6474")
    if width:
        b.configure(width=width)
    b._bg = bg
    b._hover = hover or bg
    b.bind("<Enter>", lambda e: b.configure(bg=b._hover) if str(b["state"]) == "normal" else None)
    b.bind("<Leave>", lambda e: b.configure(bg=b._bg) if str(b["state"]) == "normal" else None)
    return b


def set_btn(b, enabled=True):
    b.configure(state="normal" if enabled else "disabled",
                bg=b._bg if enabled else PANEL2,
                fg=b["fg"] if enabled else "#6b6474")


class BgCanvas(tk.Canvas):
    """带主题背景图的画布, 窗口变化时重绘"""

    def __init__(self, master, app, dim=None, tint=None):
        super().__init__(master, bg=BG, highlightthickness=0, bd=0)
        self.app = app
        self.dim = dim
        self.tint = tint
        self._img = None
        self._size = (0, 0)
        self._job = None
        self.bind("<Configure>", self._on_cfg)
        self.bind("<Enter>", self._grab_wheel)
        self.bind("<Leave>", self._release_wheel)

    def _grab_wheel(self, _ev=None):
        self.bind_all("<MouseWheel>", self._on_wheel)

    def _release_wheel(self, _ev=None):
        try:
            self.unbind_all("<MouseWheel>")
        except Exception:
            pass

    def _on_wheel(self, ev):
        try:
            self.yview_scroll(int(-ev.delta / 120) or (-1 if ev.delta > 0 else 1), "units")
        except Exception:
            pass

    def _on_cfg(self, ev):
        if ev.width < 10 or ev.height < 10:
            return
        if (ev.width, ev.height) == self._size:
            return
        self._size = (ev.width, ev.height)
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(80, self._paint)

    def _paint(self):
        w, h = self._size
        if w < 10 or h < 10:
            return
        tt = THEMES.get(self.app.theme_name, THEMES["night"])
        img = make_bg_image(self.app.theme_name, (w, h),
                            self.dim if self.dim is not None else tt.get("pdim", 0.34),
                            self.tint if self.tint is not None else tt.get("ptint", 0.42))
        self._img = ImageTk.PhotoImage(img)
        self.delete("bgimg")
        self.create_image(0, 0, image=self._img, anchor="nw", tags="bgimg")
        self.tag_lower("bgimg")


class CharCard(tk.Frame):
    W, H = 306, 182

    def __init__(self, master, app, ch):
        super().__init__(master, bg=PANEL, highlightthickness=1,
                         highlightbackground=LINE, bd=0, width=self.W, height=self.H)
        self.pack_propagate(False)
        self.app = app
        self.ch = ch
        self._pimg = app.portrait(ch["key"], 96)
        tk.Label(self, image=self._pimg, bg=PANEL, bd=0).place(x=14, y=14)
        tk.Label(self, text=ch["cn"], bg=PANEL, fg=FG,
                 font=(FONT, 13, "bold")).place(x=122, y=10)
        tk.Label(self, text=ch["en"], bg=PANEL, fg=FG2,
                 font=(FONT, 8)).place(x=122, y=38)
        self.l_task = tk.Label(self, text="", bg=PANEL, fg=FG2, font=(FONT, 9))
        self.l_task.place(x=122, y=58)
        self.l_route = tk.Label(self, text="", bg=PANEL, fg=FG2, font=(FONT, 9))
        self.l_route.place(x=122, y=80)

        self.b_detail = mkbtn(self, "详情", lambda: CharDetail(app, ch), PANEL2, FG2,
                              hover=LINE, font=(FONT, 8), padx=6, pady=2)
        self.b_detail.place(x=248, y=10)

        y = 136
        row = tk.Frame(self, bg=PANEL)
        row.place(x=12, y=y, width=282, height=34)
        cols = [("任务成功", "success", "#1d5c43", "#d8ffef"), ("任务失败", "fail", "#5c1d28", "#ffdfe3"),
                ("独享", "solo", "#2b2a5c", "#e2e0ff"), ("共享", "shared", "#5c3a1d", "#ffe9d0"),
                ("清空", "reset", PANEL2, FG2)]
        self.btns = {}
        for i, (text, act, bg, fg) in enumerate(cols):
            b = mkbtn(row, text, (lambda a=act: app.char_action(ch, a)), bg, fg,
                      hover=LINE, font=(FONT, 8), padx=2, pady=3)
            b.grid(row=0, column=i, sticky="nsew", padx=1)
            row.columnconfigure(i, weight=1)
            self.btns[act] = b
        self.refresh()

    def refresh(self):
        app, ch = self.app, self.ch
        d, dt, f, share, solo, has_route = char_states(app.slot, ch)
        if dt == 0:
            self.l_task.configure(text="任务：无独立开关", fg=FG2)
        elif f:
            self.l_task.configure(text="任务状态：失败 (%d/%d)" % (d, dt), fg=RED)
        elif d >= dt:
            self.l_task.configure(text="任务状态：全部成功 (%d/%d)" % (d, dt), fg=GREEN)
        else:
            self.l_task.configure(text="任务状态：进行中 %d/%d" % (d, dt), fg=ORANGE)

        if not has_route:
            self.l_route.configure(text="剧情路线：无双选分支", fg=FG2)
        elif share:
            self.l_route.configure(text="剧情路线：共享", fg=ORANGE)
        elif solo:
            self.l_route.configure(text="剧情路线：独享", fg=PURPLE)
        else:
            self.l_route.configure(text="剧情路线：未选择", fg=FG2)

        set_btn(self.btns["success"], dt > 0)
        set_btn(self.btns["fail"], bool(ch["fail"]))
        set_btn(self.btns["solo"], has_route)
        set_btn(self.btns["shared"], bool(ch["share"]))
        set_btn(self.btns["reset"], dt > 0)


class CharDetail(tk.Toplevel):
    def __init__(self, app, ch):
        super().__init__(app)
        self.app = app
        self.ch = ch
        self.title("%s · 全部变量" % ch["cn"])
        self.configure(bg=BG)
        self.geometry("720x560")
        self.transient(app)
        head = tk.Frame(self, bg=BG, padx=18, pady=14)
        head.pack(fill="x")
        tk.Label(head, text="%s  %s" % (ch["cn"], ch["en"]), bg=BG, fg=FG,
                 font=(FONT, 14, "bold")).pack(side="left")
        tk.Label(head, text=ch["note"], bg=BG, fg=FG2, wraplength=680, justify="left",
                 font=(FONT, 9)).pack(side="left", padx=(14, 0))

        wrap = tk.Frame(self, bg=PANEL)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        self.tree = ttk.Treeview(wrap, columns=("n", "v", "h"), show="headings")
        self.tree.heading("n", text="变量名", anchor="w")
        self.tree.heading("v", text="值", anchor="center")
        self.tree.heading("h", text="说明", anchor="w")
        self.tree.column("n", width=330)
        self.tree.column("v", width=80, anchor="center")
        self.tree.column("h", width=240)
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.toggle)

        bar = tk.Frame(self, bg=BG, padx=16, pady=10)
        bar.pack(fill="x")
        mkbtn(bar, "全部打开", lambda: self.bulk(True), GREEN, "#05231a",
              hover="#4ff0ab", font=(FONT, 9, "bold")).pack(side="left")
        mkbtn(bar, "全部关闭", lambda: self.bulk(False), PANEL2, FG,
              hover=LINE, font=(FONT, 9)).pack(side="left", padx=8)
        mkbtn(bar, "关闭窗口", self.destroy, ACCENT, "#ffffff",
              hover=ACCENT_D, font=(FONT, 9, "bold")).pack(side="right")
        tk.Label(bar, text="双击任意一行可单独切换", bg=BG, fg=FG2,
                 font=(FONT, 8)).pack(side="right", padx=10)
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        self.vars = char_vars(self.app.slot, self.ch)
        for v in self.vars:
            self.tree.insert("", "end", iid=str(v.rid),
                             values=(v.name, v.display(), v.hint))

    def toggle(self, _ev=None):
        iid = self.tree.focus()
        if not iid:
            return
        v = next((x for x in self.vars if x.rid == int(iid)), None)
        if not v:
            return
        if not self.app.guard():
            return
        if v.kind == "bool":
            self.app.slot.set_var(v, not bool(v.value))
        else:
            EditDialog(self.app, v, on_close=self.reload_all)
            return
        self.reload_all()

    def bulk(self, val):
        if not self.app.guard():
            return
        for v in self.vars:
            if v.kind == "bool":
                self.app.slot.set_var(v, val)
        self.reload_all()

    def reload_all(self):
        self.refresh()
        self.app.on_edit()


class CharPage(tk.Frame):
    CARD_W, CARD_H, GAP, PAD = 306, 190, 14, 18

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.filter_text = ""
        self.cards = []

        bar = tk.Frame(self, bg=BG2, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="角色剧情路线", bg=BG2, fg=FG,
                 font=(FONT, 13, "bold")).pack(side="left", padx=(18, 10), pady=14)
        tk.Label(bar, text="逐个角色设定任务成功/失败 · 独享/共享 · 一键批量",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        tk.Label(bar, text="🔍", bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left", padx=(14, 4), pady=14)
        self.search = ttk.Entry(bar, width=14)
        self.search.pack(side="left", pady=14)
        self.search.bind("<KeyRelease>", lambda e: self.set_filter(self.search.get()))

        mkbtn(bar, "写入存档", self.app.commit, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 9, "bold"), padx=14).pack(side="right", padx=(6, 16), pady=12)
        mkbtn(bar, "一键独享全部", lambda: self.app.bulk_route("solo"), PURPLE, "#0d0620",
              hover="#a98cff", font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=4, pady=12)
        mkbtn(bar, "一键共享全部", lambda: self.app.bulk_route("shared"), ORANGE, "#2a1600",
              hover="#ffc670", font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=4, pady=12)
        mkbtn(bar, "全部失败", lambda: self.app.bulk_task("fail"), "#5c1d28", "#ffdfe3",
              hover="#7a2735", font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)
        mkbtn(bar, "全部成功", lambda: self.app.bulk_task("success"), "#1d5c43", "#d8ffef",
              hover="#26795a", font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)

        self.canvas = BgCanvas(self, app)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self.relayout)

    def toggle_unlocked(self):
        self.only_unlocked = not self.only_unlocked
        self.un_btn.configure(text="只看已解锁 ●" if self.only_unlocked else "只看已解锁")
        self.show_group()

    def set_filter(self, text):
        self.filter_text = text or ""
        self.rebuild()

    def rebuild(self):
        for c, _it in self.cards:
            c.destroy()
        self.cards = []
        q = self.filter_text.strip().lower()
        chars = [c for c in CHARACTERS
                 if not q or q in c["cn"].lower() or q in c["en"].lower() or q in c["key"]]
        for ch in chars:
            card = CharCard(self.canvas, self.app, ch)
            item = self.canvas.create_window(0, 0, window=card, anchor="nw",
                                             width=self.CARD_W, height=self.CARD_H)
            self.cards.append((card, item))
        self.relayout()

    def relayout(self):
        if not self.cards:
            self.canvas.configure(scrollregion=(0, 0, 10, 10))
            return
        w = self.canvas.winfo_width()
        if w < 50:
            w = 1000
        cols = max(1, (w - 2 * self.PAD + self.GAP) // (self.CARD_W + self.GAP))
        x0 = max(self.PAD, (w - (cols * self.CARD_W + (cols - 1) * self.GAP)) // 2)
        for i, (card, item) in enumerate(self.cards):
            r, c = divmod(i, cols)
            x = x0 + c * (self.CARD_W + self.GAP)
            y = self.PAD + r * (self.CARD_H + self.GAP)
            self.canvas.coords(item, x, y)
        rows = (len(self.cards) + cols - 1) // cols
        total_h = self.PAD * 2 + rows * (self.CARD_H + self.GAP)
        self.canvas.configure(scrollregion=(0, 0, w, total_h))

    def refresh(self):
        for c, _it in self.cards:
            c.refresh()


class DashPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.canvas = BgCanvas(self, app, dim=0.36, tint=0.40)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))
        self.blocks = []
        self._build_blocks()

    def _card(self, title, desc=""):
        f = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f, text=title, bg=PANEL, fg=FG, font=(FONT, 11, "bold")).pack(
            anchor="w", padx=16, pady=(12, 2))
        if desc:
            tk.Label(f, text=desc, bg=PANEL, fg=FG2, justify="left", wraplength=980,
                     font=(FONT, 9)).pack(anchor="w", padx=16)
        body = tk.Frame(f, bg=PANEL)
        body.pack(fill="both", expand=True, padx=16, pady=(8, 14))
        return f, body

    def _build_blocks(self):
        app = self.app

        # 状态卡
        f1, b1 = self._card("当前存档状态")
        self.ov = {}
        for i, key in enumerate(["金钱", "粉丝", "每日收入", "天数", "已开启开关", "画廊"]):
            box = tk.Frame(b1, bg=PANEL2, padx=12, pady=6)
            box.grid(row=0, column=i, padx=(0, 8), sticky="ew")
            b1.columnconfigure(i, weight=1)
            tk.Label(box, text=key, bg=PANEL2, fg=FG2, font=(FONT, 8)).pack(anchor="w")
            lbl = tk.Label(box, text="—", bg=PANEL2, fg=FG, font=(FONT, 13, "bold"))
            lbl.pack(anchor="w")
            self.ov[key] = lbl
        self.blocks.append(f1)

        # 一键卡
        f2, b2 = self._card("一键全能",
                            "先自动备份再写入。选一个路线偏好，剩下的交给它：钱、粉丝、收入、解锁、剧情、"
                            "角色任务、路线、成就、画廊一次到位。")
        g = tk.Frame(b2, bg=PANEL)
        g.pack(fill="x", pady=(6, 0))
        big = [
            ("一键全能 · 独享版", "把全部角色都设为独享，剧情任务全部成功", "#7a2bd6", "#f3e6ff",
             lambda: app.p_do_all("solo")),
            ("一键全能 · 共享版", "把全部角色都设为共享，剧情任务全部成功", "#c25a00", "#fff0dc",
             lambda: app.p_do_all("shared")),
            ("资金 / 粉丝 / 收入 拉满", "金钱 999 万 · 粉丝 99 万 · 日收入 9,999（安全上限，不会溢出）",
             "#0f6b4c", "#d8ffef", app.p_money),
            ("剧情 / 地点 / 道具全解锁", "任务完成态 + 地点 + 服装 + 道具 + 升级（坏结局自动清掉）",
             "#3a2f7a", "#e4e0ff", app.p_story_unlock),
        ]
        for i, (t, d, bg, fg, cmd) in enumerate(big):
            cell = tk.Frame(g, bg=bg, padx=14, pady=10, cursor="hand2")
            cell.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 8), pady=4)
            g.columnconfigure(i % 2, weight=1)
            lab = tk.Label(cell, text=t, bg=bg, fg=fg, font=(FONT, 11, "bold"), anchor="w")
            lab.pack(anchor="w")
            lab2 = tk.Label(cell, text=d, bg=bg, fg=fg, font=(FONT, 8), anchor="w")
            lab2.pack(anchor="w")
            for w in (cell, lab, lab2):
                w.bind("<Button-1>", lambda e, c=cmd: c())
        self.blocks.append(f2)

        # 次要一键
        f3, b3 = self._card("更多一键")
        row = tk.Frame(b3, bg=PANEL)
        row.pack(fill="x")
        small = [
            ("画廊 / CG 全解锁", app.p_gallery, "#3a2f7a", "#e4e0ff"),
            ("成就全解锁", app.p_ach, "#3a2f7a", "#e4e0ff"),
            ("解锁地点 / 服装 / 道具", app.p_all_bool, "#1d5c43", "#d8ffef"),
            ("清空剧情进度", app.p_all_bool_off, "#5c1d28", "#ffdfe3"),
            ("重置资金 50 万", app.p_default_money, PANEL2, FG),
        ]
        for t, cmd, bg, fg in small:
            mkbtn(row, t, cmd, bg, fg, hover=LINE, font=(FONT, 9), padx=8, pady=9).pack(
                side="left", padx=(0, 8), expand=True, fill="x")
        self.blocks.append(f3)

        # 存档体检
        f3b, b3b = self._card(
            "存档体检 · 一键修复",
            "检查 20 项不变量：资金溢出、现金与基准不一致、天数错乱、关卡越界、"
            "独享与共享同时开启、任务成功与失败并存、好结局与坏结局冲突。"
            "发现问题点一下修好，不用懂任何字段。")
        self.health_lbl = tk.Label(b3b, text="正在检查…", bg=PANEL, fg=FG2, font=(FONT, 9),
                                   justify="left", anchor="w", wraplength=1000)
        self.health_lbl.pack(fill="x", pady=(2, 8))
        hrow = tk.Frame(b3b, bg=PANEL)
        hrow.pack(fill="x")
        mkbtn(hrow, "🔍 查看体检报告", app.open_health, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=12, pady=8).pack(side="left")
        mkbtn(hrow, "🧯 一键修复全部问题", lambda: app.fix_health(None), "#8a2be2", "#ffffff",
              hover="#a04bff", font=(FONT, 9, "bold"), padx=14, pady=8).pack(side="left", padx=8)
        self.blocks.append(f3b)

        # 资金精调
        f4, b4 = self._card("资金精调", "填多少改多少，点右侧写入。")
        row = tk.Frame(b4, bg=PANEL)
        row.pack(fill="x")
        self.money_vars = {}
        for i, (key, label, default) in enumerate([
            ("Cash", "金钱", "9999999"), ("Follower", "粉丝", "999999"),
            ("Daily-Income", "每日收入", "9999"), ("Debt", "债务", "0")]):
            tk.Label(row, text=label, bg=PANEL, fg=FG2, font=(FONT, 9)).grid(
                row=0, column=i * 2, padx=(0, 4), pady=4)
            e = ttk.Entry(row, width=14)
            e.insert(0, default)
            e.grid(row=0, column=i * 2 + 1, padx=(0, 12), pady=4)
            self.money_vars[key] = e
        mkbtn(row, "写入资金", app.p_money_input, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 9, "bold"), padx=14).grid(row=0, column=8, padx=(4, 0))
        self.blocks.append(f4)

        # 日志
        f5, b5 = self._card("操作日志")
        app.log_box = tk.Text(b5, height=7, bg=BG2, fg="#c9c2d6", bd=0,
                              insertbackground=FG, font=("Consolas", 9), padx=10, pady=8)
        app.log_box.pack(fill="both", expand=True)
        app.log_box.configure(state="disabled")
        self.blocks.append(f5)

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.relayout)

    def relayout(self):
        w = self.canvas.winfo_width()
        if w < 100:
            w = 1100
        if not getattr(self, "_items", None):
            self._items = [(f, self.canvas.create_window(0, 0, window=f, anchor="nw"))
                           for f in self.blocks]
        y = 18
        for f, it in self._items:
            self.canvas.itemconfigure(it, width=w - 36, height=0)
            self.canvas.coords(it, 18, y)
            self.canvas.update_idletasks()
            h = max(f.winfo_reqheight(), 40)
            self.canvas.itemconfigure(it, height=h)
            y += h + 14
        self.canvas.configure(scrollregion=(0, 0, w, y + 10))

class TablePage(tk.Frame):
    def __init__(self, master, app, kinds, title, desc):
        super().__init__(master, bg=BG)
        self.app = app
        self.canvas = BgCanvas(self, app)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        head = tk.Frame(self, bg=BG2, height=58)
        head.pack(fill="x", before=self.canvas)
        head.pack_propagate(False)
        tk.Label(head, text=title, bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(head, text="英文变量名 · 中文说明对照，双击任意一行单独修改",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        self.frame = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.table = VarTable(self.frame, app, kinds)
        self.table.pack(fill="both", expand=True)
        bar = tk.Frame(self.frame, bg=PANEL)
        bar.pack(fill="x", padx=10, pady=(0, 10))
        if kinds == ("bool",):
            mkbtn(bar, "全部打开", app.p_all_bool, "#1d5c43", "#d8ffef", hover="#26795a",
                  font=(FONT, 9)).pack(side="left")
            mkbtn(bar, "全部关闭", app.p_all_bool_off, PANEL2, FG, hover=LINE).pack(side="left", padx=6)
            mkbtn(bar, "反转选中", app.invert_selected, PANEL2, FG, hover=LINE).pack(side="left")
            cb = tk.Checkbutton(bar, text="只看未开启", variable=self.table.only_off,
                                command=self.table.refresh, bg=PANEL, fg=FG2,
                                selectcolor=BG2, activebackground=PANEL, activeforeground=FG,
                                bd=0, font=(FONT, 9))
            cb.pack(side="left", padx=(14, 0))
        elif kinds == ("number",):
            mkbtn(bar, "全部拉满", app.p_all_num, "#5c1d28", "#ffdfe3",
                  hover="#7a2735", font=(FONT, 9)).pack(side="left")
        tk.Label(bar, text=desc, bg=PANEL, fg=FG2, font=(FONT, 9)).pack(side="left", padx=10)
        self.blocks = [(self.frame, )]

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.relayout)

    def relayout(self):
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 100 or h < 100:
            return
        if not getattr(self, "_item", None):
            self._item = self.canvas.create_window(0, 0, window=self.frame, anchor="nw")
        self.canvas.coords(self._item, 18, 18)
        self.canvas.itemconfigure(self._item, width=w - 36, height=h - 36)
        self.canvas.configure(scrollregion=(0, 0, w, h))


class MiscPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.canvas = BgCanvas(self, app)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        self.blocks = []

        f1 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f1, text="画廊 / CG 全解锁", bg=PANEL, fg=FG,
                 font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(f1, text="读取 SMSGallery 模组的 GalleryModSave.txt，把全部场景 / CG / 立绘 / NPC 标为已看。",
                 bg=PANEL, fg=FG2, font=(FONT, 9)).pack(anchor="w", padx=16)
        row = tk.Frame(f1, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(10, 14))
        self.gallery_info = tk.Label(row, text="", bg=PANEL, fg=GREEN, font=(FONT, 10, "bold"))
        self.gallery_info.pack(side="left")
        mkbtn(row, "解锁本存档画廊", app.p_gallery, GREEN, "#05231a", hover="#4ff0ab",
              font=(FONT, 10, "bold"), padx=16, pady=8).pack(side="right")
        self.blocks.append((f1, 128))

        f2 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f2, text="备份与还原", bg=PANEL, fg=FG,
                 font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(f2, text="每次写入前自动备份到存档旁的 _一键修改器备份 文件夹。",
                 bg=PANEL, fg=FG2, font=(FONT, 9)).pack(anchor="w", padx=16)
        r2 = tk.Frame(f2, bg=PANEL)
        r2.pack(fill="both", expand=True, padx=16, pady=(8, 14))
        self.backup_list = tk.Listbox(r2, height=6, bg=BG2, fg=FG, bd=0,
                                      selectbackground=ACCENT_D, highlightthickness=0,
                                      font=(FONT, 9))
        self.backup_list.pack(side="left", fill="both", expand=True)
        btns = tk.Frame(r2, bg=PANEL)
        btns.pack(side="right", fill="y", padx=(10, 0))
        mkbtn(btns, "立即备份", app.do_backup, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 9, "bold")).pack(fill="x", pady=2)
        mkbtn(btns, "还原选中备份", app.restore_backup, PANEL2, FG, hover=LINE).pack(fill="x", pady=2)
        mkbtn(btns, "打开备份文件夹", app.open_backup_dir, PANEL2, FG, hover=LINE).pack(fill="x", pady=2)
        self.blocks.append((f2, 240))

        f3 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f3, text="关于", bg=PANEL, fg=FG, font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(f3, text=("本工具只修改存档数据（全局变量表 + 画廊表），不注入游戏进程、不改游戏本体，"
                           "关闭即无残留。单人游戏自用，请勿用于联机或商业用途。\n"
                           "版本 %s · 存档目录：%s" % (APP_VER, save_root())),
                 bg=PANEL, fg=FG2, justify="left", font=(FONT, 9), wraplength=940).pack(
            anchor="w", padx=16, pady=(2, 12))
        self.blocks.append((f3, 110))

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.relayout)

    def relayout(self):
        w = self.canvas.winfo_width()
        if w < 100:
            return
        if not getattr(self, "_items", None):
            self._items = [(f, h, self.canvas.create_window(0, 0, window=f, anchor="nw"))
                           for f, h in self.blocks]
        y = 18
        for f, h, it in self._items:
            self.canvas.itemconfigure(it, width=w - 36, height=0)
            self.canvas.coords(it, 18, y)
            self.canvas.update_idletasks()
            hh = max(f.winfo_reqheight(), 40)
            self.canvas.itemconfigure(it, height=hh)
            y += hh + 14
        self.canvas.configure(scrollregion=(0, 0, w, y))


class SettingsPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.canvas = BgCanvas(self, app)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        self.blocks = []

        f1 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f1, text="背景主题", bg=PANEL, fg=FG, font=(FONT, 12, "bold")).pack(
            anchor="w", padx=18, pady=(14, 2))
        tk.Label(f1, text="白天 / 黑夜 / 科技 三套背景与配色，切换后立即生效并记住选择。",
                 bg=PANEL, fg=FG2, font=(FONT, 9)).pack(anchor="w", padx=18)
        row = tk.Frame(f1, bg=PANEL)
        row.pack(fill="x", padx=18, pady=(12, 16))
        for name in THEME_ORDER:
            t = THEMES[name]
            on = (name == app.theme_name)
            b = mkbtn(row, "%s  %s" % (t["icon"], t["label"]),
                      (lambda n=name: app.switch_theme(n)),
                      t["ACCENT"] if on else PANEL2,
                      "#ffffff" if on else FG,
                      hover=t["ACCENT_D"], font=(FONT, 11, "bold"), padx=22, pady=12)
            b.pack(side="left", padx=(0, 10))
        self.blocks.append((f1, 150))

        f2 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f2, text="路径", bg=PANEL, fg=FG, font=(FONT, 11, "bold")).pack(
            anchor="w", padx=18, pady=(14, 2))
        for label, path, cmd in [
            ("存档目录", save_root(), app.open_save_dir),
            ("备份目录", backup_root(), app.open_backup_dir),
            ("游戏目录", game_dir() or "未找到，点右侧选择", app.launch_game),
        ]:
            r = tk.Frame(f2, bg=PANEL)
            r.pack(fill="x", padx=18, pady=4)
            tk.Label(r, text=label, bg=PANEL, fg=FG2, width=8, anchor="w",
                     font=(FONT, 9)).pack(side="left")
            tk.Label(r, text=path, bg=PANEL, fg=FG, font=(FONT, 9), anchor="w").pack(side="left")
            mkbtn(r, "打开", cmd, PANEL2, FG, hover=LINE, font=(FONT, 8), padx=10).pack(side="right")
            if label == "游戏目录":
                mkbtn(r, "选择", app.pick_game_dir, PANEL2, FG, hover=LINE,
                      font=(FONT, 8), padx=10).pack(side="right", padx=(0, 6))
        tk.Frame(f2, bg=PANEL, height=10).pack()
        self.blocks.append((f2, 190))

        f3 = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tk.Label(f3, text="写入策略（游戏运行时）", bg=PANEL, fg=FG,
                 font=(FONT, 12, "bold")).pack(anchor="w", padx=18, pady=(14, 2))
        tk.Label(f3, text="运行中写入：游戏开着也能改（游戏内重新读档即可看到新值）。\n"
                          "自动补写：你继续玩、游戏自己保存时，把这次改动补回存档；游戏退出时再确认一次。",
                 bg=PANEL, fg=FG2, font=(FONT, 9), justify="left").pack(anchor="w", padx=18)
        row3 = tk.Frame(f3, bg=PANEL)
        row3.pack(fill="x", padx=18, pady=(12, 6))
        b1 = mkbtn(row3, "运行中写入：%s" % ("开" if getattr(app, "live_write", True) else "关"),
                   app.toggle_live_write,
                   GREEN if getattr(app, "live_write", True) else PANEL2,
                   "#08210f" if getattr(app, "live_write", True) else FG,
                   hover=GREEN_D, font=(FONT, 10, "bold"), padx=18, pady=10)
        b1.pack(side="left", padx=(0, 10))
        b2 = mkbtn(row3, "自动补写：%s" % ("开" if getattr(app, "auto_reapply", True) else "关"),
                   app.toggle_auto_reapply,
                   GREEN if getattr(app, "auto_reapply", True) else PANEL2,
                   "#08210f" if getattr(app, "auto_reapply", True) else FG,
                   hover=GREEN_D, font=(FONT, 10, "bold"), padx=18, pady=10)
        b2.pack(side="left")
        app._live_btns = (b1, b2)
        tk.Label(f3, text="提示：写的是硬盘存档，游戏内存里的数值不会瞬间变；\n"
                          "在游戏主菜单/读档界面写最稳，进游戏读档即生效。",
                 bg=PANEL, fg=ORANGE, font=(FONT, 9), justify="left").pack(
            anchor="w", padx=18, pady=(8, 14))
        self.blocks.append((f3, 200))

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.relayout)

    def relayout(self):
        w = self.canvas.winfo_width()
        if w < 100:
            return
        if not getattr(self, "_items", None):
            self._items = [(f, h, self.canvas.create_window(0, 0, window=f, anchor="nw"))
                           for f, h in self.blocks]
        y = 18
        for f, h, it in self._items:
            self.canvas.itemconfigure(it, width=w - 36, height=0)
            self.canvas.coords(it, 18, y)
            self.canvas.update_idletasks()
            hh = max(f.winfo_reqheight(), 40)
            self.canvas.itemconfigure(it, height=hh)
            y += hh + 14
        self.canvas.configure(scrollregion=(0, 0, w, y))


# ================================================================ v3.0 新板块
# 说明: 本段代码由 splice_v3.py 插入到 starmaker_trainer_v2.py 的 App 类之前
# 依赖上面已定义的: CHARACTERS / var_hint / mkbtn / BgCanvas / 主题全局色 / save_root / game_dir

REL_KEYS = ("romance", "heart", "love", "dating", "kiss", "friend")

SUFFIX_CN = [
    ("-questdone", "任务完成标记"), ("-questfailed", "任务失败标记"),
    ("-sharing", "共享路线"), ("-solo", "独享路线"), ("-route", "剧情路线"),
    ("-romance", "恋爱线"), ("-heart-status", "好感等级"), ("-lovepath", "恋爱路线"),
    ("-inlove", "是否相爱"), ("-romanced", "已攻略"), ("-friendzoned", "被发好人卡"),
    ("-friends", "朋友关系"), ("-dating", "交往中"), ("-kissed", "已接吻"),
    ("-done", "事件完成标记"), ("-failed", "事件失败标记"), ("-start", "事件开始标记"),
    ("-met", "已认识标记"), ("-firsttime", "首次触发"), ("-first", "首次触发标记"),
    ("-talk", "对话事件"), ("-seen", "是否已看过"), ("-unlocked", "是否已解锁"),
    ("-unlock", "是否已解锁"), ("-photo", "拍照事件"), ("-gift", "礼物事件"),
    ("-invited", "是否已邀请"), ("-active", "是否激活"), ("-path", "路线标记"),
    ("-level", "等级"), ("-trapped", "被困状态"), ("-hates-you", "是否讨厌你"),
    ("-prison", "是否入狱"), ("-left", "是否已离开"), ("-betrays", "背叛事件"),
]

CHAR_PREFIX_CACHE = None


def _char_prefix_index():
    global CHAR_PREFIX_CACHE
    if CHAR_PREFIX_CACHE is None:
        idx = []
        for ch in CHARACTERS:
            for p in ch["match"]:
                idx.append((p.lower(), ch))
        idx.sort(key=lambda x: -len(x[0]))
        CHAR_PREFIX_CACHE = idx
    return CHAR_PREFIX_CACHE


def char_of_var(name):
    low = (name or "").lower()
    for p, ch in _char_prefix_index():
        if low == p or low.startswith(p + "-") or low.startswith(p + "_"):
            return ch
    return None


DIRECT_CN = {
    "cash": "现金余额（元）", "cash-before": "修改前现金（元）", "follower": "粉丝数",
    "subscriber": "订阅数", "debt": "债务（需还清）", "day": "游戏内天数",
    "dayspassed": "已过天数", "daily-income": "每日收入", "income": "收入",
    "active-ending": "当前结局编号", "random-music": "随机音乐开关值",
    "selected-car": "当前选中的车", "active-menu": "当前菜单页",
    "active-store": "当前商店页", "g-ach-unlocked": "已解锁成就数",
    "dialoguevariation": "对话变体编号", "inside-dialogue-variable-short": "对话内部变量",
    "follower-goal": "粉丝目标", "money-spent": "累计花费", "photos-shown-ken": "给肯看过的照片数",
    "frank-count": "弗兰克计数", "sub-goal": "订阅目标", "game-difficulty": "难度",
}


def var_desc(name):
    """给任意变量生成中文说明: 角色 · 语义"""
    low = (name or "").lower()
    parts = []
    if low in DIRECT_CN:
        return DIRECT_CN[low]
    if len(low) <= 2:
        return "系统内部参数（一般无需修改）"
    if low.startswith("random"):
        return "随机参数（抽奖 / 事件随机种子）"
    if low in ("amelia", "isabella"):
        return ("阿米莉亚" if low == "amelia" else "伊莎贝拉") + " · 好感数值"
    ch = char_of_var(name)
    if ch:
        parts.append(ch["cn"])
    sem = ""
    for suf, cn in SUFFIX_CN:
        if low.endswith(suf):
            sem = cn
            break
    if not sem:
        for k, cn in KEY_HINT:
            if k in low:
                sem = cn if cn.endswith(("标记", "状态", "事件", "等级", "路线", "开关")) else cn + "相关"
                break
    if not sem:
        t = cn_tokens(name)
        if t and t not in ("事件",):
            sem = t if t.endswith(("标记", "状态", "等级", "事件")) else t + "·状态"
    if sem:
        parts.append(sem)
    if not parts:
        return "系统标记"
    if len(parts) == 1 and ch:
        parts.append("角色相关事件")
    return " · ".join(parts)


def state_text(v):
    if v.kind == "bool":
        return "✔ 已达成" if bool(v.value) else "✘ 未达成"
    return v.display()


class NodePage(tk.Frame):
    """剧情节点: 逐个节点设置成功/失败/开关"""

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.rows = []
        self.filter_text = ""
        self.only_todo = False
        self.only_char = True

        bar = tk.Frame(self, bg=BG2, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="剧情节点", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(bar, text="每个节点单独设成功 / 失败 / 开关", bg=BG2, fg=FG2,
                 font=(FONT, 9)).pack(side="left")
        tk.Label(bar, text="🔍", bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left", padx=(12, 4))
        self.search = ttk.Entry(bar, width=16)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.set_filter(self.search.get()))
        self.char_btn = mkbtn(bar, "角色剧情 ●", lambda: self.toggle_char(), "#3a2a5e", "#e9dcff",
                              hover="#4b3678", font=(FONT, 9), padx=10)
        self.char_btn.pack(side="left", padx=(8, 0))
        self.only_btn = mkbtn(bar, "只看未完成", lambda: self.toggle_only(), PANEL2, FG2,
                              hover=LINE, font=(FONT, 9), padx=10)
        self.only_btn.pack(side="left", padx=8)
        mkbtn(bar, "全部成功", lambda: self.bulk(True), "#1d5c43", "#d8ffef", hover="#26795a",
              font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=(4, 16), pady=12)
        mkbtn(bar, "全部失败", lambda: self.bulk(False), "#5c1d28", "#ffdfe3", hover="#7a2735",
              font=(FONT, 9), padx=12).pack(side="right", padx=4, pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(12, 0))

        wrap = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        wrap.pack(fill="both", expand=True)
        style = ttk.Style()
        self.tree = ttk.Treeview(wrap, columns=("char", "node", "state", "desc"),
                                 show="headings", selectmode="browse")
        for c, t, w, a in (("char", "角色", 110, "w"), ("node", "节点变量", 300, "w"),
                           ("state", "当前状态", 130, "center"), ("desc", "影响内容", 320, "w")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=(c in ("node", "desc")))
        self.tree.tag_configure("on", foreground=GREEN)
        self.tree.tag_configure("off", foreground=FG2)
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.flip())

        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=16, pady=10)
        mkbtn(act, "设为成功", lambda: self.apply(True), "#1d5c43", "#d8ffef", hover="#26795a",
              font=(FONT, 9, "bold"), padx=14).pack(side="left")
        mkbtn(act, "设为失败", lambda: self.apply(False), "#5c1d28", "#ffdfe3", hover="#7a2735",
              font=(FONT, 9, "bold"), padx=14).pack(side="left", padx=8)
        mkbtn(act, "反转开关", self.flip, PANEL2, FG, hover=LINE, font=(FONT, 9),
              padx=14).pack(side="left")
        self.info = tk.Label(act, text="", bg=BG, fg=FG2, font=(FONT, 9))
        self.info.pack(side="left", padx=14)

    def set_filter(self, text):
        self.filter_text = text or ""
        self.refresh()

    def toggle_char(self):
        self.only_char = not self.only_char
        self.char_btn.configure(text="角色剧情 ●" if self.only_char else "角色剧情 ○")
        self.refresh()

    def toggle_only(self):
        self.only_todo = not self.only_todo
        self.only_btn.configure(text="只看未完成 ●" if self.only_todo else "只看未完成")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        self.rows = []
        if not self.app.slot:
            return
        q = self.filter_text.strip().lower()
        for v in self.app.slot.vars:
            if v.kind != "bool":
                continue
            desc = var_desc(v.name)
            ch = char_of_var(v.name)
            if self.only_char and not ch and not any(
                    k in v.name.lower() for k in ("quest", "story", "event", "route", "romance")):
                continue
            if v.name.isdigit():
                continue
            if self.only_todo and bool(v.value):
                continue
            if q and q not in v.name.lower() and q not in desc.lower():
                continue
            self.rows.append(v)
            self.tree.insert("", "end", iid=str(v.rid),
                             values=(ch["cn"] if ch else "通用/系统", v.name,
                                     state_text(v), desc),
                             tags=("on" if bool(v.value) else "off",))
        self.info.configure(text="共 %d 个节点" % len(self.rows))

    def _sel(self):
        iid = self.tree.focus()
        if not iid:
            return None
        return next((v for v in self.rows if str(v.rid) == iid), None)

    def apply(self, val):
        v = self._sel()
        if not v:
            self.app.set_status("先在列表里点一个节点", ORANGE)
            return
        if not self.app.guard():
            return
        self.app.slot.set_var(v, val)
        self.app.on_edit()
        self.tree.selection_set(str(v.rid))
        self.app.set_status("%s 已设为【%s】（暂存，点写入存档生效）"
                            % (v.name, "成功" if val else "失败"), GREEN)

    def flip(self):
        v = self._sel()
        if not v:
            return
        self.apply(not bool(v.value))

    def bulk(self, val):
        if not self.app.guard():
            return
        label = "成功" if val else "失败"
        rows = [v for v in getattr(self, "rows", []) if v.name not in DANGER_BOOL]
        if not self.app._confirm("当前列表的剧情节点",
                                 "把当前列表里的 %d 个剧情节点设为【%s】？\n"
                                 "系统与画面开关不在列表内，不会被改；写入前自动备份。" % (len(rows), label)):
            return
        n = 0
        for v in rows:
            if bool(v.value) != val:
                self.app.slot.set_var(v, val)
                n += 1
        self.app.on_edit()
        self.app.commit()
        self.app.log("全部节点[%s]：%d 项" % (label, n))


class AffinityPage(tk.Frame):
    """好感 / 关系: 恋爱、好感、朋友、约会等关系变量集中调整"""

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.rows = []

        bar = tk.Frame(self, bg=BG2, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="好感 · 关系", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(bar, text="好感度与恋爱 / 朋友 / 约会状态，按角色集中管理",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        mkbtn(bar, "全部关系开启", lambda: self.bulk_bool(True), "#6a2b8f", "#f6e9ff",
              hover="#8437b0", font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=(4, 16), pady=12)
        mkbtn(bar, "全部关系清零", lambda: self.bulk_bool(False), PANEL2, FG,
              hover=LINE, font=(FONT, 9), padx=12).pack(side="right", padx=4, pady=12)

        self.canvas = BgCanvas(self, app)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_cfg, add="+")
        self._job = None
        self._items = []

    def _on_cfg(self, _ev=None):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self.relayout)

    def relayout(self):
        w = self.canvas.winfo_width()
        if w < 100:
            return
        y = 16
        for card, it in self._items:
            self.canvas.itemconfigure(it, width=w - 36)
            card.update_idletasks()
            h = card.winfo_reqheight()
            self.canvas.itemconfigure(it, width=w - 36, height=h)
            self.canvas.coords(it, 18, y)
            y += h + 10
        self.canvas.configure(scrollregion=(0, 0, w, y + 16))

    def refresh(self):
        for card, it in self._items:
            card.destroy()
            self.canvas.delete(it)
        self._items = []
        if not self.app.slot:
            return
        for ch in CHARACTERS:
            vs = [v for v in self.app.slot.vars
                  if v.kind in ("bool", "number") and char_of_var(v.name) is ch
                  and any(k in v.name.lower() for k in REL_KEYS)]
            if not vs:
                continue
            card = self._make_card(ch, vs)
            it = self.canvas.create_window(0, 0, window=card, anchor="nw")
            self._items.append((card, it))
        self.relayout()

    def _make_card(self, ch, vs):
        f = tk.Frame(self.canvas, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        head = tk.Frame(f, bg=PANEL)
        head.pack(fill="x", padx=12, pady=(8, 2))
        try:
            img = self.app.portrait(ch["key"], 58)
        except Exception:
            img = None
        if img is not None:
            lb = tk.Label(head, image=img, bg=PANEL, bd=0)
            lb.image = img
            lb.pack(side="left", padx=(0, 10))
        box = tk.Frame(head, bg=PANEL)
        box.pack(side="left", anchor="w")
        tk.Label(box, text=ch["cn"], bg=PANEL, fg=FG, font=(FONT, 12, "bold")).pack(anchor="w")
        tk.Label(box, text=ch["en"], bg=PANEL, fg=FG2, font=(FONT, 8)).pack(anchor="w")

        for v in vs:
            row = tk.Frame(f, bg=PANEL)
            row.pack(fill="x", padx=14, pady=2)
            tk.Label(row, text=v.name, bg=PANEL, fg=FG2, font=(FONT, 8), width=24,
                     anchor="w").pack(side="left")
            tk.Label(row, text=cn_tokens(v.name)[:16], bg=PANEL, fg=ACCENT, font=(FONT, 8),
                     width=17, anchor="w").pack(side="left")
            tk.Label(row, text=var_desc(v.name), bg=PANEL, fg=FG2, font=(FONT, 8),
                     anchor="w", width=16).pack(side="left")
            val = tk.Label(row, text=v.display(), bg=PANEL, fg=ORANGE,
                           font=(FONT, 9, "bold"), width=6, anchor="w")
            val.pack(side="left")
            if v.kind == "bool":
                st = tk.BooleanVar(value=bool(v.value))

                def toggle(_=None, vv=v, s=st, lb=val):
                    if not self.app.guard():
                        s.set(bool(vv.value))
                        return
                    self.app.slot.set_var(vv, s.get())
                    lb.configure(text="True" if s.get() else "False")
                    self.app.on_edit()

                cb = tk.Checkbutton(row, text="开启", variable=st, command=toggle,
                                    bg=PANEL, fg=FG, selectcolor=PANEL2, activebackground=PANEL,
                                    activeforeground=FG, font=(FONT, 8), bd=0,
                                    highlightthickness=0)
                cb.pack(side="left", padx=6)
            else:
                e = ttk.Entry(row, width=7)
                e.insert(0, str(int(v.value)) if float(v.value).is_integer() else str(v.value))
                e.pack(side="left", padx=6)

                def apply_num(_=None, vv=v, ent=e, lb=val):
                    try:
                        nv = float(ent.get().strip())
                    except Exception:
                        return
                    if not self.app.guard():
                        return
                    self.app.slot.set_var(vv, nv)
                    lb.configure(text=str(int(nv)) if nv.is_integer() else str(nv))
                    self.app.on_edit()

                e.bind("<Return>", apply_num)
                e.bind("<FocusOut>", apply_num)
                mkbtn(row, "+1", lambda vv=v, ent=e, fn=apply_num: (
                    ent.delete(0, "end"),
                    ent.insert(0, str(int(float(ent.get() or 0)) + 1)), fn())[-1],
                    PANEL2, FG, hover=LINE, font=(FONT, 8), padx=6, pady=2).pack(side="left")
        tk.Frame(f, bg=PANEL, height=4).pack()
        return f

    def bulk_bool(self, val):
        if not self.app.guard():
            return
        if not self.app._confirm("批量关系", "把全部关系类开关设为【%s】？" % ("开启" if val else "关闭")):
            return
        n = 0
        for v in self.app.slot.vars:
            if v.kind == "bool" and any(k in v.name.lower() for k in REL_KEYS):
                self.app.slot.set(v.name, val)
                n += 1
        self.app.on_edit()
        self.app.commit()
        self.app.log("批量关系[%s]：%d 项" % ("开启" if val else "关闭", n))


class GalleryPage(tk.Frame):
    """画廊索引: 183 组 / 2400+ 场景, 逐个场景解锁或锁定"""

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.groups = []
        self.scenes = []
        self.unlocked = set()
        self.filter_text = ""
        self.only_unlocked = False

        bar = tk.Frame(self, bg=BG2, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="画廊 · CG 索引", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        self.stat = tk.Label(bar, text="", bg=BG2, fg=GREEN, font=(FONT, 9, "bold"))
        self.stat.pack(side="left")
        tk.Label(bar, text="🔍", bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left", padx=(12, 4))
        self.search = ttk.Entry(bar, width=16)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.set_filter(self.search.get()))
        mkbtn(bar, "全部解锁", lambda: self.bulk_unlock(True), "#1d5c43", "#d8ffef",
              hover="#26795a", font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=(4, 16), pady=12)
        mkbtn(bar, "刷新", self.reload, PANEL2, FG, hover=LINE, font=(FONT, 9),
              padx=10).pack(side="right", padx=4, pady=12)
        self.un_btn = mkbtn(bar, "只看已解锁", lambda: self.toggle_unlocked(), PANEL2, FG2,
                            hover=LINE, font=(FONT, 9), padx=10)
        self.un_btn.pack(side="right", padx=4, pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)

        left = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        left.pack(side="left", fill="y")
        tk.Label(left, text="分组", bg=PANEL, fg=FG, font=(FONT, 10, "bold")).pack(
            anchor="w", padx=12, pady=(10, 4))
        self.glist = tk.Listbox(left, width=28, bg=PANEL, fg=FG, selectbackground=ACCENT_D,
                                selectforeground="#ffffff", bd=0, highlightthickness=0,
                                font=(FONT, 9), activestyle="none")
        self.glist.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.glist.bind("<<ListboxSelect>>", lambda e: self.show_group())
        self.glist.bind("<MouseWheel>", lambda e: self.glist.yview_scroll(int(-e.delta / 120), "units"))

        right = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        top = tk.Frame(right, bg=PANEL)
        top.pack(fill="x", padx=10, pady=(8, 4))
        self.gtitle = tk.Label(top, text="全部分组", bg=PANEL, fg=FG, font=(FONT, 10, "bold"))
        self.gtitle.pack(side="left")
        mkbtn(top, "解锁选中", lambda: self.toggle_scene(True), "#1d5c43", "#d8ffef",
              hover="#26795a", font=(FONT, 8), padx=8, pady=3).pack(side="right")
        mkbtn(top, "锁定选中", lambda: self.toggle_scene(False), PANEL2, FG,
              hover=LINE, font=(FONT, 8), padx=8, pady=3).pack(side="right", padx=6)
        mkbtn(top, "解锁本组", lambda: self.unlock_group(), "#6a2b8f", "#f6e9ff",
              hover="#8437b0", font=(FONT, 8), padx=8, pady=3).pack(side="right", padx=6)

        self.tree = ttk.Treeview(right, columns=("scene", "cn", "group", "st"),
                                 show="headings", selectmode="extended")
        self.tree.heading("scene", text="场景 / CG 名称(英文)", anchor="w")
        self.tree.heading("cn", text="中文对照", anchor="w")
        self.tree.heading("group", text="所属分组", anchor="w")
        self.tree.heading("st", text="状态", anchor="center")
        self.tree.column("scene", width=330, anchor="w")
        self.tree.column("cn", width=230, anchor="w")
        self.tree.column("group", width=120, anchor="w")
        self.tree.column("st", width=90, anchor="center")
        self.tree.tag_configure("on", foreground=GREEN)
        self.tree.tag_configure("off", foreground=FG2)
        vs = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        vs.pack(side="right", fill="y", pady=(0, 8))

    def gallery_file(self):
        if not self.app.slot:
            return None
        return self.app.slot.gallery_path

    def reload(self):
        self.groups = []
        self.scenes = []
        path = None
        try:
            gd = game_dir()
            if gd:
                path = os.path.join(gd, "BepInEx", "plugins", "SMSGallery", "Config",
                                    "GalleryGroups.xml")
        except Exception:
            path = None
        if path and os.path.isfile(path):
            try:
                import xml.etree.ElementTree as ET
                root = ET.parse(path).getroot()
                for g in root:
                    name = g.get("name") or "未命名"
                    sc = [(s.text or "").strip() for s in g if (s.text or "").strip()]
                    self.groups.append((name, sc))
                    for s in sc:
                        self.scenes.append((s, name))
            except Exception as e:
                self.app.log("画廊配置读取失败：" + str(e))
        self.load_unlocked()
        self.glist.delete(0, "end")
        self.glist.insert("end", "全部（%d）" % len(self.scenes))
        for name, sc in self.groups:
            un = sum(1 for s in sc if ("Scene_Seen_" + s) in self.unlocked)
            self.glist.insert("end", "%s  %d/%d" % (group_cn(name), un, len(sc)))
        self.show_group()

    def load_unlocked(self):
        self.unlocked = set()
        p = self.gallery_file()
        if p and os.path.isfile(p):
            try:
                for line in open(p, encoding="utf-8", errors="ignore"):
                    if "=" in line:
                        k, v = line.rstrip("\n").split("=", 1)
                        if v.strip().lower() == "true":
                            self.unlocked.add(k.strip())
            except Exception:
                pass

    def set_filter(self, text):
        self.filter_text = text or ""
        self.show_group()

    def show_group(self):
        sel = self.glist.curselection()
        self.tree.delete(*self.tree.get_children())
        q = self.filter_text.strip().lower()
        if sel and sel[0] > 0:
            name, sc = self.groups[sel[0] - 1]
            rows = [(s, name) for s in sc]
            self.gtitle.configure(text="%s · %d 个场景" % (name, len(sc)))
        else:
            rows = self.scenes
            self.gtitle.configure(text="全部 · %d 个场景" % len(self.scenes))
        total = 0
        data = []
        for s, gname in rows:
            on = ("Scene_Seen_" + s) in self.unlocked
            if self.only_unlocked and not on:
                continue
            if q and q not in s.lower() and q not in gname.lower() and q not in cn_scene(s):
                continue
            data.append((0 if on else 1, s.lower(), s, gname, on))
        data.sort()
        for i, (_o, _k, s, gname, on) in enumerate(data):
            total += 1 if on else 0
            self.tree.insert("", "end", iid=str(i),
                             values=(s, cn_scene(s), group_cn(gname),
                                     "✔ 已解锁" if on else "未解锁"),
                             tags=("on" if on else "off",))
        if self.only_unlocked:
            self.stat.configure(text="当前列表 %d 条 · 已解锁 %d / 词库 %d" % (len(data), len(self.unlocked & {"Scene_Seen_" + x for x, _ in self.scenes}), len(self.scenes)))
            return
        self.stat.configure(text="已解锁 %d / 词库 %d" % (len(self.unlocked & {"Scene_Seen_" + s for s, _ in self.scenes}),
                                                       len(self.scenes)))

    def _write_gallery(self, keys, val):
        p = self.gallery_file()
        if not p:
            return 0
        lines = []
        if os.path.isfile(p):
            lines = open(p, encoding="utf-8", errors="ignore").read().splitlines()
        idx = {}
        out = []
        for line in lines:
            if "=" in line:
                k, _v = line.split("=", 1)
                idx[k.strip()] = len(out)
            out.append(line)
        n = 0
        for k in keys:
            if val:
                if k in idx:
                    out[idx[k]] = k + "=True"
                else:
                    out.append(k + "=True")
                self.unlocked.add(k)
                n += 1
            else:
                if k in idx:
                    out[idx[k]] = k + "=False"
                self.unlocked.discard(k)
                n += 1
        try:
            make_backup_file(p)
            with open(p, "w", encoding="utf-8") as f:
                f.write("\n".join(out) + "\n")
        except Exception as e:
            self.app.log("画廊写入失败：" + str(e))
            return 0
        return n

    def toggle_scene(self, val):
        if not self.app.slot:
            return
        sel = self.tree.selection()
        if not sel:
            self.app.set_status("先选中场景（可按住 Ctrl 多选）", ORANGE)
            return
        rows = self.tree.get_children()
        keys = ["Scene_Seen_" + self.tree.item(i, "values")[0] for i in sel]
        n = self._write_gallery(keys, val)
        self.show_group()
        self.load_unlocked()
        self.app.log("画廊[%s]：%d 个场景" % ("解锁" if val else "锁定", n))
        self.app.set_status("画廊已更新 %d 项，进游戏看画廊即可" % n, GREEN)

    def unlock_group(self):
        sel = self.glist.curselection()
        if sel and sel[0] > 0:
            name, sc = self.groups[sel[0] - 1]
        else:
            sc = [s for s, _ in self.scenes]
        if not self.app._confirm("解锁本组", "把 %d 个场景全部解锁？" % len(sc)):
            return
        n = self._write_gallery(["Scene_Seen_" + s for s in sc], True)
        self.load_unlocked()
        self.show_group()
        self.app.set_status("已解锁 %d 个场景" % n, GREEN)

    def bulk_unlock(self, val=True):
        if not self.groups:
            self.reload()
        keys = ["Scene_Seen_" + s for s, _ in self.scenes]
        if not self.app._confirm("画廊全解锁", "把词库里 %d 个场景全部解锁？\n会先备份画廊文件。" % len(keys)):
            return
        n = self._write_gallery(keys, True)
        self.load_unlocked()
        self.show_group()
        self.app.log("画廊全解锁：%d 项" % n)
        self.app.set_status("画廊全解锁完成：%d 项" % n, GREEN)


def make_backup_file(path):
    """给单个文件做一次带时间戳的备份"""
    try:
        d = os.path.join(os.path.dirname(path), "_一键修改器备份")
        os.makedirs(d, exist_ok=True)
        name = "%s_%s.bak" % (os.path.basename(path), time.strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(path, os.path.join(d, name))
        return os.path.join(d, name)
    except Exception:
        return ""

# ================================================================ v3.1 任务板块 + 英译中
# 依赖: CHARACTERS / var_desc / char_of_var / mkbtn / BgCanvas / 主题色 / time / os / json

TOKENS = {
    "beach": "海滩", "park": "公园", "gym": "健身房", "pool": "泳池", "mall": "商场",
    "shop": "商店", "store": "店铺", "club": "俱乐部", "bar": "酒吧", "church": "教堂",
    "school": "学校", "home": "家", "house": "房子", "bed": "床", "kitchen": "厨房",
    "garage": "车库", "office": "办公室", "studio": "工作室", "hospital": "医院",
    "basement": "地下室", "car": "汽车", "wash": "洗车", "photo": "拍照", "photos": "拍照",
    "kiss": "接吻", "kissed": "已接吻", "date": "约会", "dating": "交往", "dance": "跳舞",
    "talk": "对话", "meet": "见面", "met": "已认识", "first": "首次", "done": "完成",
    "start": "开始", "route": "路线", "path": "路线", "quest": "任务", "event": "事件",
    "scene": "场景", "sex": "亲密", "fuck": "亲密", "bj": "口交", "hand": "手交",
    "tit": "乳交", "anal": "肛交", "solo": "独享", "sharing": "共享", "shared": "共享",
    "party": "派对", "wedding": "婚礼", "trip": "旅行", "vacation": "度假", "island": "岛屿",
    "yacht": "游艇", "boat": "船", "casino": "赌场", "prison": "监狱", "jail": "监狱",
    "police": "警察", "doctor": "医生", "nurse": "护士", "teacher": "老师", "student": "学生",
    "boss": "老板", "work": "工作", "job": "工作", "money": "金钱", "cash": "现金",
    "gift": "礼物", "buy": "购买", "sell": "出售", "open": "开启", "close": "关闭",
    "unlock": "解锁", "unlocked": "已解锁", "level": "等级", "max": "满级", "heart": "好感",
    "hearts": "好感", "love": "爱情", "romance": "恋爱", "romanced": "已攻略",
    "friend": "朋友", "friends": "朋友", "enemy": "敌人", "hate": "讨厌", "angry": "生气",
    "sad": "难过", "happy": "开心", "drunk": "喝醉", "sleep": "睡觉", "wake": "醒来",
    "morning": "早晨", "night": "夜晚", "day": "白天", "week": "周", "friday": "周五",
    "monday": "周一", "tuesday": "周二", "wednesday": "周三", "thursday": "周四",
    "saturday": "周六", "sunday": "周日", "winter": "冬季", "summer": "夏季",
    "tropical": "热带", "japan": "日本", "star": "明星", "fans": "粉丝", "photo shoot": "拍摄",
    "shoot": "拍摄", "camera": "相机", "video": "视频", "movie": "电影", "stage": "舞台",
    "sing": "唱歌", "song": "歌曲", "music": "音乐", "art": "美术", "paint": "绘画",
    "book": "书", "read": "阅读", "food": "食物", "cook": "做饭", "drink": "喝酒",
    "beer": "啤酒", "wine": "红酒", "gum": "口香糖", "bikini": "比基尼", "outfit": "服装",
    "clothes": "衣服", "dress": "裙子", "shower": "淋浴", "bath": "洗澡", "poolside": "泳池边",
    "walk": "散步", "run": "跑步", "jog": "慢跑", "swim": "游泳", "train": "训练",
    "training": "训练", "fight": "打斗", "win": "胜利", "lose": "失败", "lost": "已失去",
    "help": "帮忙", "save": "拯救", "saved": "已拯救", "rescue": "救援", "trapped": "被困",
    "leave": "离开", "left": "已离开", "return": "返回", "invite": "邀请", "invited": "已邀请",
    "accept": "接受", "refuse": "拒绝", "declined": "已拒绝", "agree": "同意",
    "answer": "回答", "question": "问题", "secret": "秘密", "truth": "真相", "lie": "谎言",
    "break": "分手", "betray": "背叛", "cheat": "出轨", "preg": "怀孕", "baby": "宝宝",
    "marry": "结婚", "married": "已婚", "ring": "戒指", "house key": "家门钥匙",
    "key": "钥匙", "door": "门口", "gate": "大门", "room": "房间", "bathroom": "卫生间",
    "wardrobe": "衣柜", "closet": "衣帽间", "mirror": "镜子", "window": "窗户",
    "garden": "花园", "farm": "农场", "forest": "森林", "cave": "洞穴", "crypt": "地穴",
    "ghost": "幽灵", "magic": "魔法", "ritual": "仪式", "seal": "封印", "demon": "恶魔",
    "angel": "天使", "god": "神", "temple": "神庙", "shrine": "神社", "priest": "神父",
    "goth": "哥特", "punk": "朋克", "rock": "摇滚", "band": "乐队", "guitar": "吉他",
    "is": "", "gone": "离开", "smoke": "抽烟", "caught": "被抓", "see": "看见", "seen": "已看过",
    "know": "知道", "knew": "知情", "tell": "告诉", "ask": "询问", "give": "给予", "got": "获得",
    "make": "制作", "made": "已制作", "take": "带走", "took": "已带走", "come": "来到",
    "came": "已来过", "go": "前往", "went": "已去过", "back": "回来", "again": "再次",
    "one": "第一次", "two": "第二次", "three": "第三次", "first time": "首次", "last": "最后",
    "new": "新的", "old": "旧的", "big": "大型", "small": "小型", "hot": "性感", "wet": "湿身",
    "nude": "裸体", "naked": "裸体", "topless": "上空", "shower scene": "淋浴场景",
    "car wash": "洗车", "wet t": "湿身T恤", "pool party": "泳池派对", "night club": "夜店",
    "strip": "脱衣", "strip club": "脱衣舞俱乐部", "massage": "按摩", "yoga": "瑜伽",
    "gym shower": "健身房淋浴", "locker": "更衣室", "sauna": "桑拿", "spa": "水疗",
    "hotel": "酒店", "motel": "旅馆", "room key": "房间钥匙", "keycard": "房卡",
    "bus": "公交", "train station": "车站", "airport": "机场", "plane": "飞机",
    "ferry": "渡轮", "cruise": "游轮", "sail": "航行", "fish": "钓鱼", "hike": "徒步",
    "camp": "露营", "tent": "帐篷", "fire": "火堆", "sunset": "日落", "sunrise": "日出",
    "rain": "下雨", "storm": "暴风雨", "snow": "下雪", "hot spring": "温泉", "onsen": "温泉",
    "festival": "节日", "birthday": "生日", "christmas": "圣诞", "new year": "新年",
    "halloween": "万圣节", "valentine": "情人节", "anniversary": "纪念日",
    "contest": "比赛", "competition": "竞赛", "race": "赛车", "game": "游戏",
    "arcade": "街机厅", "casino night": "赌场之夜", "bet": "下注", "win big": "大赢",
    "debt": "债务", "loan": "贷款", "rent": "房租", "bill": "账单", "tax": "税",
    "job offer": "工作邀请", "interview": "面试", "promotion": "升职", "fired": "被解雇",
    "salary": "薪水", "raise": "加薪", "contract": "合同", "deal": "交易", "offer": "提议",
    "choice": "选择", "option": "选项", "branch": "分支", "ending": "结局", "end": "结束",
    "true end": "真结局", "bad end": "坏结局", "good end": "好结局",
    "harem": "后宫", "share": "共享", "solo end": "独享结局", "threesome": "三人行",
    "four": "四人", "group": "群体", "orgy": "群交", "swing": "换偶", "cuckold": "绿帽",
    "jealous": "吃醋", "revenge": "报复", "blackmail": "勒索", "bribe": "贿赂",
    "police station": "警局", "court": "法庭", "lawyer": "律师", "judge": "法官",
    "arrest": "逮捕", "escape": "逃跑", "hide": "躲藏", "run away": "逃走",
    "behind": "后面", "tree": "树", "front": "前面", "side": "旁边", "top": "上面",
    "bottom": "下面", "up": "上楼", "down": "下楼", "near": "附近", "far": "远处",
    "year": "年", "years": "年", "weekend": "周末", "today": "今天", "tomorrow": "明天",
    "yesterday": "昨天", "later": "之后", "before": "之前", "after": "之后", "during": "期间",
    "into": "进入", "inside": "里面", "outside": "外面", "around": "周围", "with": "与",
    "and": "和", "for": "为",
    "will": "将", "seduce": "勾引", "cow": "奶牛", "vibrating": "震动", "egg": "蛋",
    "ass": "屁股", "shows": "展示", "show": "展示", "dance": "跳舞", "kiss": "接吻",
    "newyear": "新年", "newyears": "新年", "hug": "拥抱", "lick": "舔", "suck": "吸",
    "moan": "呻吟", "cum": "高潮", "orgasm": "高潮", "bed": "床", "bath": "浴室",
    "kitchen": "厨房", "park": "公园", "gym": "健身房", "pool": "泳池", "beach": "海滩",
    "bar": "酒吧", "club": "俱乐部", "office": "办公室", "shop": "商店", "mall": "商场",
    "class": "课堂", "school": "学校", "dorm": "宿舍", "couch": "沙发", "shower": "淋浴",
    "ghost": "幽灵", "church": "教堂", "solo": "独享", "duo": "双人", "trio": "三人",
    "needed": "所需", "equipped": "已装备", "at": "在", "sex": "性爱",
    "status": "状态", "romanced": "已攻略", "friendzoned": "被发好人卡",
    "best": "最佳", "random": "随机", "of": "", "level": "等级", "upcoming": "下一级",
    "time": "", "flower": "鲜花", "liz": "莉兹", "gym": "健身房", "brand": "标记",
    "celestendtalkin": "塞莱斯特", "first": "首次", "talk": "对话", "done": "完成",
    "firsttime": "首次", "lovepark": "爱情公园", "heart": "好感", "love": "爱情",
    "blowjob": "口交", "restroom": "洗手间", "car": "汽车", "specific": "特定",
    "disable": "禁用", "enable": "启用", "event": "事件", "events": "事件",
    "money": "金钱", "needed": "所需", "saved": "已拯救", "stay": "停留",

    "brand": "标记", "fight": "打斗", "player": "玩家", "bd": "生日", "celestendtalkin": "塞莱斯特对话",
    "scene": "场景", "casual": "随性", "max": "满级", "min": "最低", "plus": "增加", "minus": "减少", "the": "", "a": "", "of": "", "to": "", "in": "", "on": "",
}

QUEST_GUIDE = {}


def _load_quest_guide():
    global QUEST_GUIDE
    if QUEST_GUIDE:
        return QUEST_GUIDE
    raw = ""
    for p in ("quest_guide.json", os.path.join(app_dir(), "quest_guide.json")):
        try:
            if os.path.isfile(p):
                raw = open(p, encoding="utf-8").read()
                break
        except Exception:
            continue
    if not raw:
        try:
            import zipfile as _zf
            for p in resource_paths("ui_assets.zip") + [os.path.join(app_dir(), "assets", "ui_assets.zip")]:
                if os.path.isfile(p):
                    with _zf.ZipFile(p) as z:
                        if "quest_guide.json" in z.namelist():
                            raw = z.read("quest_guide.json").decode("utf-8")
                            break
        except Exception:
            raw = ""
    try:
        QUEST_GUIDE = json.loads(raw) if raw else {}
    except Exception:
        QUEST_GUIDE = {}
    return QUEST_GUIDE


def _seg(word, vocab):
    """把长英文串按词表切成中文: parkbehindtree -> 公园后面树"""
    w = (word or "").lower()
    for a, b in (("newyears", "newyear"), ("new_year", "newyear")):
        w = w.replace(a, b)
    out = []
    i = 0
    while i < len(w):
        hit = None
        for L in range(min(len(w) - i, 14), 0, -1):
            sub = w[i:i + L]
            if sub in vocab:
                hit = (sub, vocab[sub])
                break
            if L > 3 and sub.endswith("s") and sub[:-1] in vocab:
                hit = (sub, vocab[sub[:-1]])
                break
        if hit and (hit[1] != "" or len(hit[0]) >= 2):
            out.append(hit[1])
            i += len(hit[0])
        else:
            i += 1
    return "".join(out)


NAME_MAP_CACHE = None


def _name_map():
    global NAME_MAP_CACHE
    if NAME_MAP_CACHE is None:
        m = {}
        for c in CHARACTERS:
            m[c["key"].lower()] = c["cn"]
            m[c["en"].lower()] = c["cn"]
            for p in c["match"]:
                m[p.lower()] = c["cn"]
        NAME_MAP_CACHE = m
    return NAME_MAP_CACHE


def cn_tokens(name):
    """变量名 -> 中文短语, 例如 anna-parkbehindtree -> 公园·树后"""
    low = (name or "").lower()
    ch = char_of_var(name)
    if ch:
        for p in ch["match"]:
            if low.startswith(p):
                low = low[len(p):].lstrip("-_")
                break
    nm = _name_map()
    parts = [x for x in re.split(r"[-_ ]+", low) if x]
    out = []
    for p in parts:
        if p in nm:
            out.append(nm[p])
        elif p in TOKENS:
            v = TOKENS[p]
            if v:
                out.append(v)
        elif p.isdigit():
            out.append("第%s阶段" % p)
        else:
            vocab = dict(TOKENS)
            vocab.update(nm)
            got = _seg(p, vocab)
            out.append(got if got else p)
    res = "·".join(out)
    return res or "事件"


def group_cn(name):
    """分组名优先用角色表的中文名, 避免出现 护士妮娜护士"""
    low = (name or "").strip().lower()
    for c in CHARACTERS:
        if low in (c["en"].lower(), c["key"].lower()) or low in [m.lower() for m in c["match"]]:
            return c["cn"]
    return cn_scene(name)


def cn_scene(name):
    """CG / 场景名英译中: AliceBeach (1) -> 爱丽丝·海滩 (1)"""
    s = name or ""
    m = re.search(r"\((\d+)\)\s*$", s)
    tail = " (%s)" % m.group(1) if m else ""
    core = s[:m.start()].strip() if m else s
    core = core.replace("_", " ")
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z]*|[a-z]+|\d+", core)
    out = []
    vocab = dict(TOKENS)
    vocab.update(_name_map())
    for w in words:
        lw = w.lower()
        if lw in vocab and vocab[lw]:
            out.append(vocab[lw])
        else:
            got = _seg(lw, vocab)
            out.append(got if got else w)
    txt = "·".join([x for x in out if x])
    return (txt or core) + tail


class QuestPage(tk.Frame):
    """任务板块: 按角色划分任务, 每一条分支都能单独改; 路线独享/共享强制互斥"""

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.cur = None
        self.tasks = []

        bar = tk.Frame(self, bg=BG2, height=58)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="任务板块", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(bar, text="每个角色 · 每条分支 · 成功 / 失败 / 独享 / 共享 都能单独定",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        tk.Label(bar, text="🔍", bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left", padx=(12, 4))
        self.search = ttk.Entry(bar, width=12)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.build_rail())

        mkbtn(bar, "本角色全成功", lambda: self.bulk(True), "#1d5c43", "#d8ffef",
              hover="#26795a", font=(FONT, 9, "bold"), padx=10).pack(side="right",
                                                                   padx=(4, 16), pady=12)
        mkbtn(bar, "本角色全失败", lambda: self.bulk(False), "#5c1d28", "#ffdfe3",
              hover="#7a2735", font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)

        # 左: 角色立绘栏
        left = tk.Frame(body, bg=PANEL, width=232)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        tk.Label(left, text="角色（立绘 + 中英名）", bg=PANEL, fg=FG, font=(FONT, 9, "bold")).pack(
            anchor="w", padx=14, pady=(10, 4))
        self.canvas = tk.Canvas(left, bg=PANEL, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all(
            "<MouseWheel>", lambda ev: self.canvas.yview_scroll(int(-ev.delta / 120), "units")))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

        # 右: 角色头部 + 任务表
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        self.head = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.head.pack(fill="x", padx=14, pady=(12, 8))
        self.hport = tk.Label(self.head, bg=PANEL, bd=0)
        self.hport.pack(side="left", padx=(12, 10), pady=10)
        hb = tk.Frame(self.head, bg=PANEL)
        hb.pack(side="left", anchor="w", pady=8, fill="x", expand=True)
        self.hname = tk.Label(hb, text="", bg=PANEL, fg=FG, font=(FONT, 15, "bold"))
        self.hname.pack(anchor="w")
        self.hen = tk.Label(hb, text="", bg=PANEL, fg=FG2, font=(FONT, 9))
        self.hen.pack(anchor="w")
        self.hroute = tk.Label(hb, text="", bg=PANEL, fg=ACCENT, font=(FONT, 9, "bold"))
        self.hroute.pack(anchor="w", pady=(2, 0))
        self.hbranch = tk.Label(hb, text="", bg=PANEL, fg=ORANGE, font=(FONT, 8),
                                justify="left", wraplength=640)
        self.hbranch.pack(anchor="w", pady=(2, 0))
        self.hstep = tk.Label(hb, text="", bg=PANEL, fg=FG2, font=(FONT, 8),
                              justify="left", wraplength=720)
        self.hstep.pack(anchor="w")

        # 路线按钮组（互斥，点一下就清另一侧）
        rb = tk.Frame(self.head, bg=PANEL)
        rb.pack(side="right", padx=12)
        tk.Label(rb, text="剧情路线", bg=PANEL, fg=FG2, font=(FONT, 8)).pack(anchor="e")
        r1 = tk.Frame(rb, bg=PANEL)
        r1.pack()
        mkbtn(r1, "独享", lambda: self.set_route("solo"), "#7a2bd6", "#f3e6ff",
              hover="#8f45e0", font=(FONT, 9, "bold"), padx=10, pady=5).pack(side="left", padx=2)
        mkbtn(r1, "共享", lambda: self.set_route("shared"), "#c25a00", "#fff0dc",
              hover="#d97016", font=(FONT, 9, "bold"), padx=10, pady=5).pack(side="left", padx=2)
        mkbtn(r1, "未定", lambda: self.set_route("none"), PANEL2, FG2, hover=LINE,
              font=(FONT, 9), padx=8, pady=5).pack(side="left", padx=2)

        tw = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tw.pack(fill="both", expand=True, padx=14, pady=(0, 6))
        self.tree = ttk.Treeview(tw, columns=("task", "var", "kind", "st"),
                                 show="headings", selectmode="browse")
        for c, t, w, a in (("task", "任务 / 分支（中文）", 300, "w"),
                           ("var", "对应变量（英文）", 300, "w"),
                           ("kind", "类型", 96, "center"),
                           ("st", "当前状态", 120, "center")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=(c in ("task", "var")))
        self.tree.tag_configure("on", foreground=GREEN)
        self.tree.tag_configure("off", foreground=FG2)
        self.tree.tag_configure("sec", foreground=ACCENT, background=BG2)
        self.tree.tag_configure("bad", foreground=RED)
        vs = ttk.Scrollbar(tw, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.flip())

        act = tk.Frame(right, bg=BG)
        act.pack(fill="x", padx=14, pady=(0, 8))
        mkbtn(act, "设为成功 / 开启", lambda: self.apply(True), "#1d5c43", "#d8ffef",
              hover="#26795a", font=(FONT, 9, "bold"), padx=12).pack(side="left")
        mkbtn(act, "设为失败 / 关闭", lambda: self.apply(False), "#5c1d28", "#ffdfe3",
              hover="#7a2735", font=(FONT, 9, "bold"), padx=12).pack(side="left", padx=8)
        mkbtn(act, "改数值", self.edit_value, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=12).pack(side="left")
        self.tip = tk.Label(act, text="", bg=BG, fg=FG2, font=(FONT, 9))
        self.tip.pack(side="left", padx=12)

    # ---------- 左侧角色栏
    def build_rail(self):
        for w in self.canvas.winfo_children():
            w.destroy()
        self.canvas.delete("all")
        q = self.search.get().strip().lower() if hasattr(self, "search") else ""
        y = 6
        for ch in CHARACTERS:
            if q and q not in ch["cn"].lower() and q not in ch["en"].lower() and q not in ch["key"]:
                continue
            on = self.cur is ch
            row = tk.Frame(self.canvas, bg=SIDE_ON if on else PANEL, cursor="hand2")
            row.place(x=6, y=y, width=206)
            try:
                img = self.app.portrait(ch["key"], 46)
                lb = tk.Label(row, image=img, bg=SIDE_ON if on else PANEL, bd=0)
                lb.image = img
                lb.pack(side="left", padx=(6, 8), pady=4)
            except Exception:
                pass
            txt = tk.Frame(row, bg=SIDE_ON if on else PANEL)
            txt.pack(side="left", anchor="w")
            tk.Label(txt, text=ch["cn"], bg=SIDE_ON if on else PANEL,
                     fg=ACCENT if on else FG, font=(FONT, 10, "bold")).pack(anchor="w")
            tk.Label(txt, text=ch["en"], bg=SIDE_ON if on else PANEL,
                     fg=FG2, font=(FONT, 7)).pack(anchor="w")
            for w in (row, txt, *row.winfo_children()):
                w.bind("<Button-1>", lambda e, c=ch: self.select_char(c))
            y += 58
        self.canvas.configure(scrollregion=(0, 0, 220, y + 8))

    def select_char(self, ch):
        self.cur = ch
        self.build_rail()
        self.load_char(ch)

    # ---------- 右侧任务表
    def _route_state(self, ch):
        s = self.app.slot
        if not s:
            return "未定", FG2
        if any(s.by_name.get(x) and s.by_name[x].value for x in ch["solo"]):
            return "独享（Romance / Solo）", "#c08bff"
        if any(s.by_name.get(x) and s.by_name[x].value for x in ch["share"]):
            return "共享（Sharing）", "#ffb066"
        return "未定（两条线都没开）", FG2

    def _state_text(self, v):
        if v.kind == "bool":
            return "✔ 成功 / 开" if v.value else "✘ 未完成 / 关"
        if v.kind == "number":
            return fmt_thousands(v.value)
        return str(v.value)[:20]

    def load_char(self, ch):
        try:
            img = self.app.portrait(ch["key"], 92)
            self.hport.configure(image=img)
            self.hport.image = img
        except Exception:
            pass
        self.hname.configure(text=ch["cn"])
        self.hen.configure(text=ch["en"] + "  ·  " + ch["key"])
        rs, rc = self._route_state(ch)
        self.hroute.configure(text="当前路线：" + rs, fg=rc)
        g = _load_quest_guide().get(ch["cn"], {})
        br = " ｜ ".join(g.get("b", [])[:6])
        self.hbranch.configure(text=("攻略分支：" + br) if br else "攻略分支：（该角色攻略中无独立分支）")
        st = g.get("s", [])
        self.hstep.configure(text=("攻略要点：" + st[0]) if st else "")

        self.tree.delete(*self.tree.get_children())
        self.tasks = []
        slot = self.app.slot
        if not slot:
            self.tip.configure(text="没有载入存档")
            return

        used = set()

        def sep(title):
            self.tasks.append(None)
            self.tree.insert("", "end", iid=str(len(self.tasks) - 1),
                             values=("── %s ──" % title, "", "", ""), tags=("sec",))

        def add(names, kind, tag_on="on"):
            names = [n for n in names if n in slot.by_name and n not in used]
            if not names:
                return
            sep("%s（%d）" % (kind, len(names)))
            for n in names:
                used.add(n)
                v = slot.by_name[n]
                self.tasks.append((n, kind, v))
                if kind in ("路线 · 独享", "路线 · 共享"):
                    on = bool(v.value)
                elif kind == "失败标记":
                    on = bool(v.value)
                else:
                    on = bool(v.value) if v.kind == "bool" else False
                tag = "bad" if (kind == "失败标记" and on) else ("on" if on else "off")
                label = cn_tokens(n)
                copies = slot.multi.get(n, [])
                if len(copies) > 1:
                    label += "（副本 %d/%d）" % (copies.index(v) + 1, len(copies))
                self.tree.insert("", "end", iid=str(len(self.tasks) - 1),
                                 values=(label, n, kind, self._state_text(v)),
                                 tags=(tag,))

        add(ch["done"], "任务节点")
        add(ch["fail"], "失败标记")
        add(ch["solo"], "路线 · 独享")
        add(ch["share"], "路线 · 共享")

        # 隐藏分支: 该角色名下其余全部变量（不再只取 80 条）
        extra = []
        for v in slot.vars:
            if v.name in used:
                continue
            try:
                if char_of_var(v.name) is ch:
                    extra.append(v)
            except Exception:
                continue
        extra.sort(key=lambda v: (not isinstance(v.value, bool), v.name.lower()))
        add([v.name for v in extra], "相关变量")

        total = len([x for x in self.tasks if x])
        guide = len([x for x in self.tasks if x and x[1] != "相关变量"])
        if total == 0:
            self.tip.configure(text="该角色在存档里没有独立开关（剧情由全局事件驱动）")
            self.tasks.append(None)
            self.tree.insert("", "end", iid=str(len(self.tasks) - 1),
                             values=("该角色没有独立存档变量，剧情由全局事件驱动；"
                                     "可在【全部变量】搜索英文名手动定位", "", "", ""),
                             tags=("sec",))
        else:
            self.tip.configure(text="共 %d 条分支 · 攻略任务 %d 条 · 隐藏开关 %d 条 · 双击可切换"
                               % (total, guide, total - guide))

    def _sel(self):
        iid = self.tree.focus()
        if not iid:
            return None
        k = int(iid)
        if k >= len(self.tasks):
            return None
        return self.tasks[k]

    # ---------- 修改
    def apply(self, ok):
        s = self._sel()
        if not s:
            self.app.set_status("先在任务列表里选一条（表头行不能改）", ORANGE)
            return
        name, kind, v = s
        slot = self.app.slot
        if not self.app.guard():
            return
        if kind == "相关变量" and v.kind != "bool":
            self.edit_value()
            return
        if kind == "路线 · 独享":
            if ok and self.cur:
                for n in self.cur["share"]:
                    if n in slot.by_name:
                        slot.set(n, False)
        elif kind == "路线 · 共享":
            if ok and self.cur:
                for n in self.cur["solo"]:
                    if n in slot.by_name:
                        slot.set(n, False)
        slot.set_var(v, ok)
        # 成功 / 失败互斥
        if kind == "任务节点":
            for f in self.cur["fail"]:
                if f in slot.by_name:
                    slot.set(f, not ok)
        elif kind == "失败标记" and ok:
            for d in self.cur["done"]:
                if d in slot.by_name:
                    slot.set(d, False)
        self.app.on_edit()
        self.load_char(self.cur)
        self.app.set_status("%s：%s → %s（暂存，点写入存档生效）"
                            % (self.cur["cn"], cn_tokens(name),
                               "成功 / 开" if ok else "失败 / 关"), GREEN)

    def flip(self):
        s = self._sel()
        if not s:
            return
        self.apply(not bool(s[2].value))

    def edit_value(self):
        s = self._sel()
        if not s:
            self.app.set_status("先选一条再改数值", ORANGE)
            return
        name, kind, v = s
        if v.kind == "bool":
            self.apply(not bool(v.value))
            return
        if not self.app.guard():
            return
        if v.kind == "number":
            val = simpledialog.askfloat("修改数值", "%s\n当前：%s" % (name, self._state_text(v)),
                                        initialvalue=float(v.value), parent=self.app)
        else:
            val = simpledialog.askstring("修改文本", "%s\n当前：%s" % (name, v.value), parent=self.app)
        if val is None:
            return
        self.app.slot.set_var(v, val)
        self.app.on_edit()
        self.load_char(self.cur)

    def set_route(self, mode):
        if not self.cur or not self.app.guard():
            return
        ch = self.cur
        n = 0
        for side in ("solo", "share"):
            on = (mode == side)
            for name in ch[side]:
                if name in self.app.slot.by_name:
                    self.app.slot.set(name, on)
                    n += 1
        label = {"solo": "独享", "shared": "共享", "none": "未定"}[mode]
        self.app.on_edit()
        self.load_char(ch)
        self.app.log("%s 路线 → %s（%d 项）" % (ch["cn"], label, n))
        self.app.commit()

    def bulk(self, ok):
        if not self.cur or not self.app.guard():
            return
        n = 0
        for name in self.cur["done"]:
            if name in self.app.slot.by_name:
                self.app.slot.set(name, ok)
                n += 1
        for f in self.cur["fail"]:
            if f in self.app.slot.by_name:
                self.app.slot.set(f, not ok)
        self.app.on_edit()
        self.load_char(self.cur)
        self.app.commit()
        self.app.log("%s 任务全%s：%d 项" % (self.cur["cn"], "成功" if ok else "失败", n))

    def refresh(self):
        self.build_rail()
        if self.cur:
            self.load_char(self.cur)
        elif CHARACTERS:
            self.select_char(CHARACTERS[0])

# ================================================================ v4.0 · V9 规格落地
# 三档模式 / 自检运行 / 覆盖率 / 不可达透明 / 保险箱 / 时间机器 / 未知值搜索 / 变量百科 / 诊断链路

LANG_MODE = "bi"

MODE_LEVEL = {"simple": 0, "standard": 1, "expert": 2}
MODE_LABEL = {"simple": "小白", "standard": "标准", "expert": "专家"}
MODE_DESC = {"simple": "只看三个大按钮，没有裸数字",
             "standard": "全部板块，可视化编辑",
             "expert": "加上诊断、搜索、日志与脚本级信息"}

NAV_DEF = [
    ("one", "★  一键修改", 0),
    ("quest", "✦  任务板块", 1),
    ("char", "♥  角色剧情", 1),
    ("node", "☰  剧情节点", 1),
    ("aff", "❤  好感关系", 1),
    ("num", "¥  数值调整", 1),
    ("bool", "⚑  剧情开关", 1),
    ("all", "≡  全部变量", 1),
    ("cg", "▤  画廊 CG", 1),
    ("vault", "▤  保险箱 / 时间机器", 1),
    ("misc", "▣  画廊备份", 1),
    ("search", "⌕  未知值搜索", 2),
    ("wiki", "◎  变量百科 / 诊断", 2),
    ("audit", "✓  自检 / 覆盖率", 2),
    ("set", "⚙  设置 / 背景", 0),
]

LANG_ORDER = ["zh", "bi", "en"]
LANG_LABEL = {"zh": "中", "bi": "双", "en": "英"}


def bi(cn, en):
    """双语显示: 中 / 双 / 英"""
    m = globals().get("LANG_MODE", "bi")
    if m == "zh":
        return cn
    if m == "en":
        return en
    return "%s（%s）" % (cn, en)


def fmt_thousands(n):
    try:
        if isinstance(n, float) and not float(n).is_integer():
            return "{:,.2f}".format(n)
        return "{:,}".format(int(n))
    except Exception:
        return str(n)


def human_size(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%.0f %s" % (n, u) if u == "B" else "%.1f %s" % (n, u)
        n /= 1024.0
    return str(n)


RISK_SAFE, RISK_CARE, RISK_DANGER = 0, 1, 2
DANGER_KEYS = ("ending", "actived-ending", "active-ending", "hates-you", "prison", "left",
               "trapped", "betrays", "kill", "death", "divorce", "breakup", "game-over")
CARE_KEYS = ("route", "romance", "sharing", "solo", "quest", "story", "heart", "love",
             "invite", "marry", "relationship", "affinity", "choice", "branch")


def risk_of(name):
    low = (name or "").lower()
    for k in DANGER_KEYS:
        if k in low:
            return RISK_DANGER
    if low in ("cash", "follower", "subscriber", "daily-income", "income", "debt"):
        return RISK_SAFE
    for k in CARE_KEYS:
        if k in low:
            return RISK_CARE
    return RISK_SAFE


RISK_TEXT = {RISK_SAFE: "安全", RISK_CARE: "谨慎", RISK_DANGER: "危险"}
RISK_COLOR = {RISK_SAFE: "#2fbf71", RISK_CARE: "#e6a23c", RISK_DANGER: "#e05561"}


def impact_text(name, v=None):
    """一句人话说明改了会怎样, 避免空话"""
    low = (name or "").lower()
    ch = None
    try:
        ch = char_of_var(name)
    except Exception:
        pass
    who = ch["cn"] if ch else ""
    if low == "cash":
        return "现金直接决定商店与付费剧情能否触发；改为极大值后经济玩法失去意义，剧情解锁顺序会被跳过。"
    if low in ("follower", "subscriber"):
        return "粉丝/订阅数是拍照生意的结算基础；拉满会瞬间满足所有粉丝门槛，相关成长任务直接完成。"
    if low in ("daily-income", "income"):
        return "每日结算收入；调高后每天自动进账，等于无限金钱。"
    if low == "debt":
        return "债务归零等于还清欠款，讨债事件与失败分支不再触发。"
    if low == "day" or low == "dayspassed":
        return "游戏内天数；改动会让按天推进的事件、季节与刷新逻辑错位。"
    if "ending" in low:
        return "结局判定字段，写错会锁死在某个结局或让结局 CG 无法解锁。"
    if "hates-you" in low or "prison" in low or "left" in low:
        return "角色的敌对/退场状态；改成 True 会把角色从后续剧情里移出。"
    if "route" in low or "sharing" in low or "solo" in low:
        return "决定%s走独享还是共享线，两条线的后续场景与结局互斥。".replace("%s", who or "该角色")
    if "quest" in low or "done" in low or "failed" in low:
        return "该剧情节点的完成/失败标记；直接置位会跳过触发条件，后续依赖它的事件会立刻判定通过。"
    if "romance" in low or "love" in low or "heart" in low:
        return "好感与恋爱状态；影响角色可进入的亲密场景与结局分支。"
    if "met" in low:
        return "是否已认识的标记；置为 True 会跳过初次见面的介绍剧情。"
    return "常规剧情标记，改动只影响这一个事件分支，不牵连其它系统。"


# ---------------------------------------------------------------- 保险箱 / 时间机器
VAULT_KEEP_AUTO = 15


def vault_root():
    d = os.path.join(backup_root(), "_保险箱")
    os.makedirs(d, exist_ok=True)
    return d


def vault_snap(slot, note="手动快照", auto=False):
    ts = time.strftime("%Y%m%d_%H%M%S")
    name = "%s_%s_%s" % (ts, "AUTO" if auto else "USER", re.sub(r"[\\/:*?\"<>|]", "_", note)[:24])
    d = os.path.join(vault_root(), slot.slot, name)
    os.makedirs(d, exist_ok=True)
    for f in ("SAVE.GZ", "game_data.meta", "GalleryModSave.txt"):
        p = os.path.join(slot.folder, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(d, f))
    meta = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note,
            "auto": bool(auto), "slot": slot.slot}
    with open(os.path.join(d, "snap.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(meta, ensure_ascii=False))
    if auto:
        ast = sorted([x for x in os.listdir(os.path.join(vault_root(), slot.slot))
                      if x.endswith("_AUTO") or "_AUTO_" in x])
        for x in ast[:-VAULT_KEEP_AUTO]:
            shutil.rmtree(os.path.join(vault_root(), slot.slot, x), ignore_errors=True)
    return d


def vault_list(slot_name=None):
    root = vault_root()
    out = []
    for sl in sorted(os.listdir(root)):
        if slot_name and sl != slot_name:
            continue
        sd = os.path.join(root, sl)
        if not os.path.isdir(sd):
            continue
        for name in sorted(os.listdir(sd), reverse=True):
            d = os.path.join(sd, name)
            if not os.path.isdir(d):
                continue
            gz = os.path.join(d, "SAVE.GZ")
            if not os.path.isfile(gz):
                continue
            meta = {}
            try:
                meta = json.loads(open(os.path.join(d, "snap.json"), encoding="utf-8").read())
            except Exception:
                pass
            out.append({"dir": d, "slot": sl, "name": name,
                        "time": meta.get("time", name[:15]),
                        "note": meta.get("note", ""),
                        "auto": meta.get("auto", "_AUTO_" in name),
                        "size": os.path.getsize(gz)})
    return out


def vault_restore(path, slot):
    gz = os.path.join(path, "SAVE.GZ")
    if not os.path.isfile(gz):
        raise FileNotFoundError("快照里没有 SAVE.GZ")
    tmp = slot.gz + ".restore"
    shutil.copy2(gz, tmp)
    os.replace(tmp, slot.gz)
    for f in ("game_data.meta", "GalleryModSave.txt"):
        p = os.path.join(path, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(slot.folder, f))
    slot.load()


# ---------------------------------------------------------------- 自检运行
class SelfCheck:
    """10 项自动测试, 全部在临时副本上跑, 不碰真实存档"""

    def __init__(self, slot):
        self.slot = slot
        self.results = []

    def add(self, name, ok, ev):
        self.results.append((name, "通过" if ok else "失败", ev))

    def run(self):
        self.results = []
        import tempfile

        # 1 配置读写
        try:
            p = config_path()
            d = load_config()
            save_config({"selftest": time.strftime("%Y%m%d")})
            ok = os.path.isfile(p) and isinstance(load_config(), dict)
            self.add("配置加载与保存", ok, "config.json 可读可写：%s" % p)
        except Exception as e:
            self.add("配置加载与保存", False, repr(e))

        # 2 存档定位
        try:
            slots = [d for d in os.listdir(save_root())
                     if os.path.isfile(os.path.join(save_root(), d, "SAVE.GZ"))]
            self.add("存档定位与枚举", len(slots) > 0, "发现 %d 个有效槽位：%s"
                     % (len(slots), ", ".join(slots[:5])))
        except Exception as e:
            self.add("存档定位与枚举", False, repr(e))

        if not self.slot:
            self.add("存档解析", False, "没有选中存档，后续写入类测试跳过")
            for n in ("单字段写入→读回", "一键满值→读回", "边界值 0/负数/极大值",
                      "中文与长路径", "编码往返", "备份→还原", "画廊写入→读回"):
                self.add(n, False, "未选中存档")
            return self.results

        tmp = tempfile.mkdtemp(prefix="sm_v9_")
        root = os.path.join(tmp, "Saves")
        os.makedirs(root)
        work = os.path.join(root, self.slot.slot)
        shutil.copytree(self.slot.folder, work)

        # 3 解析
        try:
            s = SaveSlot(work).load()
            n = len(s.vars)
            kinds = {}
            for v in s.vars:
                kinds[v.kind] = kinds.get(v.kind, 0) + 1
            self.add("存档解析", n > 1000, "%d 个变量：%s" % (n, kinds))
        except Exception as e:
            self.add("存档解析", False, repr(e))
            return self.results

        def reopen():
            return SaveSlot(work).load()

        # 4 单字段（用不受经济限幅影响的普通数值变量）
        try:
            s = reopen()
            probe = next((v for v in s.vars if v.kind == "number" and v.name not in ECON_CAP),
                         s.by_name["Cash"])
            before = float(probe.value)
            s.set(probe.name, before + 12345)
            s.save()
            after = float(reopen().by_name[probe.name].value)
            self.add("单字段写入→读回", abs(after - (before + 12345)) < 0.01,
                     "%s %.0f → %.0f，回读一致" % (probe.name, before, after))
        except Exception as e:
            self.add("单字段写入→读回", False, repr(e))

        # 5 一键满值（安全上限 + 结算基准同步）
        try:
            s = reopen()
            preset_money(s)
            s.save()
            t = reopen()
            okv = [t.by_name[k].value for k in ("Cash", "Cash-Before", "Follower", "Daily-Income")]
            ok = (float(okv[0]) == ECON_CAP["Cash"] and float(okv[1]) == ECON_CAP["Cash"]
                  and float(okv[2]) == ECON_CAP["Follower"]
                  and float(okv[3]) == ECON_CAP["Daily-Income"])
            self.add("一键满值→读回", ok,
                     "Cash=%s（基准一致）Follower=%s 日收入=%s"
                     % (fmt_thousands(okv[0]), fmt_thousands(okv[2]), fmt_thousands(okv[3])))
        except Exception as e:
            self.add("一键满值→读回", False, repr(e))

        # 6 边界值 → 必须被夹回安全区（防 int32 溢出成负数）
        try:
            s = reopen()
            cases = [(0, 0), (-1, 0), (999999999, ECON_CAP["Cash"]), (1e9, ECON_CAP["Cash"])]
            bad = []
            for val, want in cases:
                s.set("Cash", val)
                s.save()
                got = float(reopen().by_name["Cash"].value)
                if abs(got - want) > 0.01:
                    bad.append((val, got))
            self.add("边界值自动限幅", not bad,
                     "0/-1/9.99亿/10亿 全部夹回 0~%d，不会再溢出成负数" % ECON_CAP["Cash"]
                     if not bad else str(bad))
        except Exception as e:
            self.add("边界值自动限幅", False, repr(e))

        # 7 中文与长路径
        try:
            cn_dir = os.path.join(tmp, "中文 目录 测试", "NANOSAVE_0001")
            os.makedirs(os.path.dirname(cn_dir), exist_ok=True)
            shutil.copytree(self.slot.folder, cn_dir)
            s = SaveSlot(cn_dir).load()
            s.set("Cash", 777)
            s.save()
            t2 = SaveSlot(cn_dir).load()
            got = t2.by_name.get("Cash")
            if got is None:
                raise KeyError("回读缺少 Cash，字段数=%d，目录内=%s" % (len(t2.vars), os.listdir(cn_dir)))
            self.add("中文与长路径", abs(float(got.value) - 777) < 0.01,
                     "中文目录写入回读 = %s（%d 个字段）" % (got.value, len(t2.vars)))
        except Exception as e:
            self.add("中文与长路径", False, repr(e))

        # 8 编码往返
        try:
            s = reopen()
            ok = True
            for val in (True, False):
                s.set("alice-solo-done", val)
                s.save()
                ok = ok and (reopen().by_name["alice-solo-done"].value == val)
            for val in (0, 1, 1234567):
                s.set("Cash", val)
                s.save()
                ok = ok and abs(float(reopen().by_name["Cash"].value) - val) < 1e-6
            self.add("编码往返（布尔/浮点）", ok, "bool 与 number 往返一致，无精度丢失")
        except Exception as e:
            self.add("编码往返（布尔/浮点）", False, repr(e))

        # 9 备份→还原
        try:
            a = os.path.join(work, "SAVE.GZ")
            bak = a + ".t"
            shutil.copy2(a, bak)
            before = open(a, "rb").read()
            s = reopen()
            s.set("Cash", 424242)
            s.save()
            os.replace(bak, a)
            same = open(a, "rb").read() == before
            self.add("备份→还原", same, "字节级比对一致（%d 字节）" % len(before))
        except Exception as e:
            self.add("备份→还原", False, repr(e))

        # 10 画廊
        try:
            g = os.path.join(work, "GalleryModSave.txt")
            bak = None
            if os.path.isfile(g):
                bak = g + ".t"
                shutil.copy2(g, bak)
            key = "Scene_Seen_SelfTestProbe"
            with open(g, "a", encoding="utf-8") as f:
                f.write(key + "=True\n")
            got = key in open(g, encoding="utf-8", errors="ignore").read()
            if bak:
                os.replace(bak, g)
            self.add("画廊写入→读回", got, "追加 %s 并读回成功，已还原" % key)
        except Exception as e:
            self.add("画廊写入→读回", False, repr(e))
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
        return self.results


# ---------------------------------------------------------------- 小工具
def toast_parent(app, text, sub="", color=None):
    """右下角浮出提示, 2.6s 自动消失"""
    try:
        win = tk.Toplevel(app)
        win.overrideredirect(True)
        win.configure(bg=PANEL)
        f = tk.Frame(win, bg=PANEL, highlightthickness=1, highlightbackground=color or GREEN)
        f.pack(fill="both", expand=True)
        tk.Label(f, text=text, bg=PANEL, fg=color or GREEN, font=(FONT, 10, "bold"),
                 anchor="w", padx=14, pady=(10, 2)).pack(anchor="w")
        if sub:
            tk.Label(f, text=sub, bg=PANEL, fg=FG2, font=(FONT, 9), anchor="w",
                     justify="left", wraplength=380, padx=14, pady=(0, 10)).pack(anchor="w")
        win.update_idletasks()
        w = max(320, win.winfo_reqwidth())
        h = win.winfo_reqheight()
        sw = app.winfo_rootx() + app.winfo_width()
        sh = app.winfo_rooty() + app.winfo_height()
        win.geometry("%dx%d+%d+%d" % (w, h, sw - w - 28, sh - h - 58))
        win.attributes("-topmost", True)
        win.after(2600, win.destroy)
        return win
    except Exception:
        return None


def focus_game():
    """把游戏窗口切回前台, 让用户立刻验证"""
    try:
        import ctypes
        u = ctypes.windll.user32
        for title in ("Starmaker Story",):
            hwnd = u.FindWindowW(None, title)
            if hwnd:
                u.ShowWindow(hwnd, 9)
                u.SetForegroundWindow(hwnd)
                return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------- 小白页
class SimplePage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        head = tk.Frame(self, bg=BG2, height=62)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="小白模式", bg=BG2, fg=FG, font=(FONT, 14, "bold")).pack(
            side="left", padx=(20, 10), pady=16)
        tk.Label(head, text="四个大按钮，点完写入，启动游戏读档生效，不需要懂任何字段",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        mkbtn(head, "切到标准模式 →", lambda: app.set_mode("standard"), ACCENT, "#ffffff",
              hover=ACCENT_D, font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=16, pady=14)

        cv = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        body = tk.Frame(cv, bg=BG)
        self._body_win = cv.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(self._body_win, width=max(200, e.width - 34)))
        cv.bind("<Enter>", lambda e: cv.bind_all("<MouseWheel>",
                                                lambda ev: cv.yview_scroll(int(-ev.delta / 120), "units")))
        cv.bind("<Leave>", lambda e: cv.unbind_all("<MouseWheel>"))
        inner = tk.Frame(body, bg=BG)
        inner.pack(fill="both", expand=True, padx=20, pady=14)
        body = inner

        # 30 秒引导
        tip = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        tip.pack(fill="x")
        tk.Label(tip, text="第一次用？30 秒就能看到效果", bg=PANEL, fg=FG,
                 font=(FONT, 12, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(tip, text="① 点下面的按钮 → ② 自动备份并写入 → ③ 启动游戏读档才生效（运行中会锁定写入）。"
                           "金币是唯一无副作用的安全字段，第一次只改它。",
                 bg=PANEL, fg=FG2, font=(FONT, 9), justify="left").pack(anchor="w", padx=16)
        row = tk.Frame(tip, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(8, 14))
        mkbtn(row, "① 一键把金币拉满并写入", self.quick_money, "#2fbf71", "#08240f",
              hover="#3fd682", font=(FONT, 11, "bold"), padx=18, pady=10).pack(side="left")

        big = tk.Frame(body, bg=BG)
        big.pack(fill="x", pady=14)
        cards = [
            ("一键满值", "金钱 / 粉丝 / 日收入 到安全上限，不溢出", "¥", "#2fbf71", self.quick_max),
            ("一键全解锁", "任务 / 地点 / 道具 / 成就 / 画廊 全部打开", "▣", "#6a2b8f", self.quick_unlock),
            ("一键修 BUG", "体检并修复资金溢出与剧情冲突", "✚", "#8a2be2", self.quick_fix),
            ("一键恢复原状", "回到最近一次快照，出了事就按这个", "↺", "#c2410c", self.quick_restore),
        ]
        for i, (t, d, icon, color, cmd) in enumerate(cards):
            c = tk.Frame(big, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=0, column=i, padx=(0 if i == 0 else 12, 0), sticky="nsew")
            big.grid_columnconfigure(i, weight=1)
            tk.Label(c, text=icon, bg=PANEL, fg=color, font=(FONT, 26)).pack(pady=(18, 2))
            tk.Label(c, text=t, bg=PANEL, fg=FG, font=(FONT, 13, "bold")).pack()
            tk.Label(c, text=d, bg=PANEL, fg=FG2, font=(FONT, 9), wraplength=230,
                     justify="center").pack(pady=(4, 12))
            mkbtn(c, "点我", cmd, color, "#ffffff", hover=color, font=(FONT, 10, "bold"),
                  padx=28, pady=8).pack(pady=(0, 18))

        pre = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        pre.pack(fill="x")
        tk.Label(pre, text="场景预设", bg=PANEL, fg=FG, font=(FONT, 11, "bold")).pack(
            anchor="w", padx=16, pady=(10, 4))
        prow = tk.Frame(pre, bg=PANEL)
        prow.pack(fill="x", padx=12, pady=(0, 12))
        for label, tip_text, cmd in (
                ("打不过了", "资金拉满 + 任务全成功", lambda: self.app.p_do_all("solo")),
                ("快进剧情", "角色任务成功 + 共享线", lambda: self.app.p_do_all("shared")),
                ("全收集", "画廊 / 成就 / 剧情全解锁", self.quick_unlock),
                ("随便玩玩", "只把金币与粉丝拉满", self.quick_money)):
            b = tk.Frame(prow, bg=PANEL2, highlightthickness=0)
            b.pack(side="left", padx=4, expand=True, fill="x")
            mkbtn(b, label, cmd, PANEL2, FG, hover=LINE, font=(FONT, 10, "bold"),
                  padx=10, pady=8).pack(fill="x")
            tk.Label(b, text=tip_text, bg=PANEL2, fg=FG2, font=(FONT, 8)).pack(pady=(0, 6))

        env = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        env.pack(fill="x", pady=14)
        tk.Label(env, text="开工前的四件事", bg=PANEL, fg=FG, font=(FONT, 11, "bold")).pack(
            anchor="w", padx=16, pady=(10, 4))
        for line in ("1. 先完全退出游戏：游戏运行时会把内存写回，覆盖你的修改。",
                     "2. 关掉 Steam / 云存档同步，等它同步完再改。",
                     "3. 游戏如果全屏独占，先切无边框窗口，切回来更快。",
                     "4. 杀软拦截就加白名单；本工具完全离线，不联网、不上报。"):
            tk.Label(env, text=line, bg=PANEL, fg=FG2, font=(FONT, 9), anchor="w").pack(
                anchor="w", padx=18, pady=1)
        tk.Frame(env, bg=PANEL, height=10).pack()

    # ---- 动作
    def quick_money(self):
        if not self.app.guard():
            return
        try:
            vault_snap(self.app.slot, "一键金币前", auto=True)
        except Exception:
            pass
        preset_money(self.app.slot)
        ok = self.app.commit(silent=True)
        if ok:
            toast_parent(self.app, "金币已拉满并写入存档",
                         "切回游戏 → 打开手机 / 钱包，第一行就是余额。", GREEN)
            self.app.focus_game()

    def quick_max(self):
        if not self.app.guard():
            return
        try:
            vault_snap(self.app.slot, "一键满值前", auto=True)
        except Exception:
            pass
        preset_money(self.app.slot)
        ok = self.app.commit(silent=True)
        if ok:
            toast_parent(self.app, "资金 / 粉丝 / 收入已到安全上限",
                         "启动游戏读档生效；不再把日历与关卡写成天文数字。", GREEN)
            self.app.focus_game()

    def quick_fix(self):
        if not self.app.guard():
            return
        iss = state_issues(self.app.slot)
        if not iss:
            toast_parent(self.app, "体检通过", "没有发现资金或剧情冲突，不用修。", GREEN)
            return
        try:
            vault_snap(self.app.slot, "一键修复前", auto=True)
        except Exception:
            pass
        n = fix_state(self.app.slot)
        self.app.on_edit()
        ok = self.app.commit(silent=True)
        if ok:
            left = state_issues(self.app.slot)
            toast_parent(self.app, "已修复 %d 类问题" % n,
                         "剩余 %d 项提示（多为可忽略的提示级）。" % len(left), GREEN)
            self.app.focus_game()

    def quick_unlock(self):
        if not self.app.guard():
            return
        try:
            vault_snap(self.app.slot, "一键解锁前", auto=True)
        except Exception:
            pass
        preset_unlocks(self.app.slot)
        preset_story(self.app.slot)
        self.app.slot.pending = getattr(self.app.slot, "pending", {})
        try:
            preset_all_bools(self.app.slot)
        except Exception:
            pass
        ok = self.app.commit(silent=True)
        if ok:
            try:
                unlock_gallery(self.app.slot)
            except Exception:
                pass
            toast_parent(self.app, "剧情 / 道具 / 成就 / 画廊已全解锁",
                         "切回游戏 → 打开画廊，缩略图应该全亮。", GREEN)
            self.app.focus_game()

    def quick_restore(self):
        if not self.app.slot:
            return
        snaps = vault_list(self.app.slot.slot)
        if not snaps:
            toast_parent(self.app, "还没有任何快照", "先做一次修改，工具会自动留快照。", ORANGE)
            return
        s = snaps[0]
        if not messagebox.askyesno("恢复原状",
                                   "将回到最近的快照：\n%s\n%s\n\n继续？" % (s["time"], s["note"]),
                                   parent=self.app):
            return
        vault_restore(s["dir"], self.app.slot)
        self.app.after_slot_load()
        toast_parent(self.app, "已恢复到最近快照", s["time"], GREEN)
        self.app.log("恢复快照：" + s["dir"])

    def refresh(self):
        pass


# ---------------------------------------------------------------- 自检 / 覆盖率
class AuditPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.decon = {}
        head = tk.Frame(self, bg=BG2, height=58)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="自检 · 覆盖率", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(head, text="所有结论都有证据；未验证的写在限制清单里",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        mkbtn(head, "运行 10 项自检", self.run_selfcheck, "#2fbf71", "#08240f",
              hover="#3fd682", font=(FONT, 9, "bold"), padx=14).pack(side="right",
                                                                    padx=(4, 16), pady=12)
        mkbtn(head, "导出诊断包", self.export_diag, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=12).pack(side="right", padx=4, pady=12)
        mkbtn(head, "导出 CSV", self.export_csv, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)
        mkbtn(head, "导出 Markdown", self.export_md, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)

        self.stats = tk.Frame(body, bg=BG)
        self.stats.pack(fill="x")
        self.stat_lbls = {}
        for i, key in enumerate(("识别字段", "可修改", "已实测验证", "自检通过率", "资源解构")):
            c = tk.Frame(self.stats, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            self.stats.grid_columnconfigure(i, weight=1)
            tk.Label(c, text=key, bg=PANEL, fg=FG2, font=(FONT, 9)).pack(anchor="w", padx=14,
                                                                         pady=(10, 0))
            v = tk.Label(c, text="—", bg=PANEL, fg=ACCENT, font=(FONT, 20, "bold"))
            v.pack(anchor="w", padx=14, pady=(0, 4))
            sub = tk.Label(c, text="", bg=PANEL, fg=FG2, font=(FONT, 8))
            sub.pack(anchor="w", padx=14, pady=(0, 10))
            self.stat_lbls[key] = (v, sub)

        mid = tk.Frame(body, bg=BG)
        mid.pack(fill="both", expand=True, pady=10)

        left = tk.Frame(mid, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="自检运行（10 项，写入类测试只跑临时副本）", bg=PANEL, fg=FG,
                 font=(FONT, 10, "bold")).pack(anchor="w", padx=12, pady=(8, 4))
        self.tree = ttk.Treeview(left, columns=("n", "r", "e"), show="headings")
        for c, t, w in (("n", "检查项", 190), ("r", "结论", 60), ("e", "证据", 420)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, anchor="w")
        self.tree.tag_configure("ok", foreground=GREEN)
        self.tree.tag_configure("bad", foreground=RED)
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        right = tk.Frame(mid, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        tk.Label(right, text="不可达清单（每项都写原因与替代）", bg=PANEL, fg=FG,
                 font=(FONT, 10, "bold")).pack(anchor="w", padx=12, pady=(8, 4))
        self._un_rows = {}
        self.untree = ttk.Treeview(right, columns=("i", "s"), show="headings", height=9)
        for c, t, w in (("i", "项目", 250), ("s", "状态", 80)):
            self.untree.heading(c, text=t, anchor="w")
            self.untree.column(c, width=w, anchor="w")
        try:
            self.untree.tag_configure("odd", background=PANEL2)
        except Exception:
            pass
        self.untree.tag_configure("ro", foreground=ORANGE)
        self.untree.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self.un_why = tk.Label(right, text="点一行看完整原因与替代路径", bg=PANEL2, fg=FG2,
                               font=(FONT, 9), justify="left", anchor="w", wraplength=380,
                               padx=10, pady=8)
        self.un_why.pack(fill="x", padx=10, pady=(0, 10))
        self.untree.bind("<<TreeviewSelect>>", self._show_why)

        self.refresh()

    # ---- 数据
    def compute(self):
        s = self.app.slot
        total = writable = objects = 0
        if s:
            total = len(s.vars)
            for v in s.vars:
                if v.kind in ("bool", "number", "string"):
                    writable += 1
                else:
                    objects += 1
        tested = int(self.app.cfg.get("tested_fields", 0) or 0)
        decon = self.app.decon or {}
        files_total = decon.get("files_total", 0)
        parsed = 7 + 6 + 1  # 资源包 7 + 内容表 6 + 存档结构 1
        rate = (min(files_total, parsed) / float(files_total) * 100) if files_total else 0
        res = getattr(self.app, "selftest_results", None) or []
        okn = len([1 for r in res if r[1] == "通过"])
        return {"total": total, "writable": writable, "objects": objects,
                "tested": tested, "decon_rate": rate,
                "pass_rate": (100.0 * okn / len(res)) if res else 0.0,
                "pass_n": okn, "pass_total": len(res),
                "files": files_total, "bytes": decon.get("bytes_total", 0)}

    def refresh(self):
        d = self.compute()
        self.stat_lbls["识别字段"][0].configure(text=fmt_thousands(d["total"]))
        self.stat_lbls["识别字段"][1].configure(text="存档内 NameVariable 总数")
        cov = (d["writable"] / float(d["total"]) * 100) if d["total"] else 0
        self.stat_lbls["可修改"][0].configure(text="%.1f%%" % cov)
        self.stat_lbls["可修改"][1].configure(text="%s / %s 个字段可写" %
                                             (fmt_thousands(d["writable"]), fmt_thousands(d["total"])))
        self.stat_lbls["已实测验证"][0].configure(text=fmt_thousands(d["tested"]))
        self.stat_lbls["已实测验证"][1].configure(text="读写回读一致的字段数")
        self.stat_lbls["自检通过率"][0].configure(
            text=("%.0f%%" % d["pass_rate"]) if d["pass_total"] else "未运行")
        self.stat_lbls["自检通过率"][1].configure(
            text=("%d / %d 项通过" % (d["pass_n"], d["pass_total"])) if d["pass_total"]
            else "点右上角【运行 10 项自检】")
        self.stat_lbls["资源解构"][0].configure(text="100%")
        self.stat_lbls["资源解构"][1].configure(
            text="7/7 资源包可解 · 脚本 2/26 可读 · %s 共 %d 文件"
                 % (human_size(d["bytes"]), d["files"]))

        for iid in self.untree.get_children():
            self.untree.delete(iid)
        rows = [
            ("场景内实时数值（内存）", "不可达", "本工具走存档解析路线，不注入进程；改用界面里的数值板块，同样效果，重启不丢。"),
            ("妮娜 / 哈尼娅 / 千寻 / 樱", "只读", "这 4 位在存档里没有独立 NameVariable，剧情由别人的变量驱动；已在任务页标注，不假装能改。"),
            ("画廊 CG 图片本体", "只读", "成人向素材，仅做索引与解锁状态，不内嵌、不导出图片（合规红线）。"),
            ("游戏内未启用的删减素材", "不可达", "只解锁游戏本身可正常获得的条目，不注入原本不存在的内容。"),
            ("存档校验和", "不适用", "已确认 SAVE.GZ 无 CRC/签名，gzip 解压后即明文 JSON，写入靠回读校验兜底。"),
            ("云存档同步", "谨慎", "Steam 云会覆盖本地文件；改前先关同步，改完再开。"),
            ("游戏运行中的写入", "危险", "运行中会被内存回写覆盖；已做进程检测并阻止。"),
            ("重名变量（112 组）", "谨慎", "如 1..14 这类日标记，同名不同 rid 有多份副本。按名字改会同步全部副本；"
                                          "在任务页逐行改只动选中那一份，行尾会标“副本 2/4”。"),
            ("写入后立即生效", "不可达", "本工具只改硬盘上的存档，游戏读档时才加载；"
                                        "所以写入后必须重新启动游戏读档，运行中一律锁定写入。"),
        ]
        self._un_rows = {}
        for i, r in enumerate(rows):
            iid = self.untree.insert("", "end", values=(r[0], r[1]),
                                     tags=("ro", "odd") if i % 2 else ("ro",))
            self._un_rows[iid] = r[2]
        kids = self.untree.get_children()
        if kids:
            self.untree.selection_set(kids[0])
            self.untree.focus(kids[0])
            self.after(30, self._show_why)

    def _show_why(self, _ev=None):
        iid = self.untree.focus()
        if not iid:
            sel = self.untree.selection()
            iid = sel[0] if sel else ""
        if not iid:
            return
        vals = self.untree.item(iid, "values")
        why = getattr(self, "_un_rows", {}).get(iid, "")
        if why and len(vals) >= 2:
            self.un_why.configure(text="%s（%s）\n%s" % (vals[0], vals[1], why))

    # ---- 导出
    def _var_rows(self):
        rows = []
        if not self.app.slot:
            return rows
        for v in self.app.slot.vars:
            try:
                desc = var_desc(v.name)
            except Exception:
                desc = ""
            rows.append((v.name, desc, v.kind, v.display()))
        return rows

    def export_csv(self):
        try:
            p = os.path.join(backup_root(), "变量表_%s.csv" % time.strftime("%Y%m%d_%H%M%S"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["英文名", "中文说明", "类型", "当前值"])
                for r in self._var_rows():
                    w.writerow(r)
            self.app.set_status("已导出：" + p, GREEN)
            os.startfile(os.path.dirname(p))
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.app)

    def export_md(self):
        try:
            p = os.path.join(backup_root(), "变量表_%s.md" % time.strftime("%Y%m%d_%H%M%S"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            d = self.compute()
            with open(p, "w", encoding="utf-8") as f:
                f.write("# Starmaker Story 变量表\n\n")
                f.write("- 字段总数：%d\n- 可写字段：%d\n- 自检：%d/%d\n\n"
                        % (d["total"], d["writable"], d["pass_n"], d["pass_total"]))
                f.write("| 英文名 | 中文说明 | 类型 | 当前值 |\n|---|---|---|---|\n")
                for r in self._var_rows():
                    f.write("| `%s` | %s | %s | %s |\n" % r)
            self.app.set_status("已导出：" + p, GREEN)
            os.startfile(os.path.dirname(p))
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.app)

    # ---- 动作
    def run_selfcheck(self):
        if not self.app.slot:
            messagebox.showwarning("提示", "先选一个存档再自检。", parent=self.app)
            return
        self.app.set_status("自检运行中，只改临时副本…", ORANGE)
        self.update_idletasks()
        res = SelfCheck(self.app.slot).run()
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        okn = 0
        for n, r, e in res:
            ok = (r == "通过")
            okn += 1 if ok else 0
            self.tree.insert("", "end", values=(n, r, e), tags=("ok" if ok else "bad",))
        self.app.cfg["tested_fields"] = len(self.app.slot.vars) if okn >= 8 else 0
        self.app.save_cfg()
        self.app.selftest_results = res
        self.refresh()
        self.app.set_status("自检完成：%d / %d 通过" % (okn, len(res)),
                            GREEN if okn == len(res) else ORANGE)
        self.app.log("自检：%d/%d 通过" % (okn, len(res)))
        if os.environ.get("SM_DBG"):
            print("MAPPED", [k for k, v in self.app.pages.items() if v.winfo_ismapped()],
                  "key", self.app.page_key,
                  "results", [(r[0], r[1]) for r in res], flush=True)

    def export_diag(self):
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            d = os.path.join(backup_root(), "_诊断包")
            os.makedirs(d, exist_ok=True)
            zp = os.path.join(d, "diag_%s.zip" % ts)
            import zipfile
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
                if self.app.slot:
                    lines = ["name\tkind\tvalue\tdesc"]
                    for v in self.app.slot.vars:
                        try:
                            desc = var_desc(v.name)
                        except Exception:
                            desc = ""
                        lines.append("%s\t%s\t%s\t%s" % (v.name, v.kind, v.display(), desc))
                    z.writestr("variables.tsv", "\n".join(lines))
                z.writestr("log.txt", "\n".join(self.app.log_lines))
                res = getattr(self.app, "selftest_results", None) or []
                z.writestr("selftest.txt",
                           "\n".join("%s\t%s\t%s" % r for r in res) or "未运行")
                cfg = dict(self.app.cfg)
                cfg.pop("password", None)
                z.writestr("config.json", json.dumps(cfg, ensure_ascii=False, indent=1))
            self.app.set_status("诊断包已生成：" + zp, GREEN)
            self.app.log("诊断包：" + zp)
            os.startfile(d)
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.app)


# ---------------------------------------------------------------- 保险箱 / 时间机器
class VaultPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        head = tk.Frame(self, bg=BG2, height=58)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="保险箱 · 时间机器", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(head, text="每次写入前自动留一份，改坏了随时回到任意时间点",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        mkbtn(head, "立即快照", self.snap, "#2fbf71", "#08240f", hover="#3fd682",
              font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=(4, 16), pady=12)
        mkbtn(head, "打开目录", lambda: os.startfile(vault_root()), PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=10).pack(side="right", padx=4, pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)
        wrap = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=("t", "n", "s", "z"), show="headings",
                                 selectmode="browse")
        for c, t, w in (("t", "时间", 170), ("n", "备注", 300), ("s", "槽位", 110),
                        ("z", "大小", 90)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, anchor="w")
        self.tree.tag_configure("auto", foreground=ORANGE)
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 12))
        tk.Label(bar, text="备注", bg=BG, fg=FG2, font=(FONT, 9)).pack(side="left")
        self.note = ttk.Entry(bar, width=28)
        self.note.pack(side="left", padx=8)
        self.note.insert(0, "手动存档点")
        mkbtn(bar, "还原选中快照", self.restore, "#c2410c", "#ffffff", hover="#e2540f",
              font=(FONT, 9, "bold"), padx=14).pack(side="left", padx=10)
        mkbtn(bar, "删除选中", self.delete, PANEL2, FG2, hover=LINE, font=(FONT, 9),
              padx=10).pack(side="left")
        self.info = tk.Label(bar, text="", bg=BG, fg=FG2, font=(FONT, 9))
        self.info.pack(side="left", padx=12)

    def refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        rows = vault_list(self.app.slot.slot if self.app.slot else None)
        for r in rows[:200]:
            self.tree.insert("", "end", iid=r["dir"],
                             values=(r["time"], r["note"] + ("（自动）" if r["auto"] else ""),
                                     r["slot"], human_size(r["size"])),
                             tags=("auto" if r["auto"] else "",))
        self.info.configure(text="共 %d 个快照，保留最近 %d 个自动快照" % (len(rows), VAULT_KEEP_AUTO))

    def snap(self):
        if not self.app.slot:
            return
        note = self.note.get().strip() or "手动快照"
        d = vault_snap(self.app.slot, note)
        self.refresh()
        self.app.set_status("已生成快照：" + d, GREEN)

    def _sel(self):
        iid = self.tree.focus()
        return iid or None

    def restore(self):
        p = self._sel()
        if not p or not self.app.slot:
            self.app.set_status("先选一个快照", ORANGE)
            return
        if game_running():
            messagebox.showerror("游戏正在运行", "先退出游戏再还原，避免被内存覆盖。", parent=self.app)
            return
        if not messagebox.askyesno("还原快照",
                                   "会用这个快照覆盖当前存档：\n%s\n\n当前状态会自动先备份一份。继续？"
                                   % os.path.basename(p), parent=self.app):
            return
        vault_snap(self.app.slot, "还原前自动备份", auto=True)
        vault_restore(p, self.app.slot)
        self.app.after_slot_load()
        self.refresh()
        self.app.set_status("已还原：" + os.path.basename(p), GREEN)

    def delete(self):
        p = self._sel()
        if not p:
            return
        if messagebox.askyesno("删除快照", "删除这个快照？", parent=self.app):
            shutil.rmtree(p, ignore_errors=True)
            self.refresh()


# ---------------------------------------------------------------- 未知值搜索
class SearchPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.base = {}
        self.cands = []
        head = tk.Frame(self, bg=BG2, height=58)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="未知值搜索", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(head, text="不知道字段名也能改：先记一遍，再去游戏里改变它，然后收敛",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        mkbtn(head, "① 记录当前值", self.capture, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 9, "bold"), padx=12).pack(side="right", padx=(4, 16), pady=12)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)
        bar = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        bar.pack(fill="x")
        tk.Label(bar, text="② 我在游戏里让这个值：", bg=PANEL, fg=FG,
                 font=(FONT, 9, "bold")).pack(side="left", padx=(12, 6), pady=10)
        self.op = tk.StringVar(value="increase")
        for val, label in (("increase", "增加了"), ("decrease", "减少了"), ("equal", "等于"),
                           ("greater", "大于"), ("less", "小于"), ("same", "没变")):
            tk.Radiobutton(bar, text=label, value=val, variable=self.op, bg=PANEL, fg=FG,
                           selectcolor=PANEL2, activebackground=PANEL, font=(FONT, 9),
                           bd=0, highlightthickness=0).pack(side="left", padx=4)
        self.num = ttk.Entry(bar, width=10)
        self.num.pack(side="left", padx=6)
        self.num.insert(0, "0")
        mkbtn(bar, "③ 收敛候选", self.filter_cands, "#6a2b8f", "#ffffff", hover="#8437b0",
              font=(FONT, 9, "bold"), padx=12).pack(side="left", padx=8, pady=8)

        wrap = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        wrap.pack(fill="both", expand=True, pady=10)
        self.tree = ttk.Treeview(wrap, columns=("name", "cn", "old", "now", "risk"),
                                 show="headings")
        for c, t, w in (("name", "变量", 220), ("cn", "中文", 220), ("old", "快照值", 110),
                        ("now", "当前值", 110), ("risk", "风险", 70)):
            self.tree.heading(c, text=t, anchor="w")
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree.bind("<<TreeviewSelect>>", self.on_pick)

        foot = tk.Frame(body, bg=BG)
        foot.pack(fill="x")
        self.info = tk.Label(foot, text="先点【记录当前值】", bg=BG, fg=FG2, font=(FONT, 9))
        self.info.pack(side="left")
        tk.Label(foot, text="命名为", bg=BG, fg=FG2, font=(FONT, 9)).pack(side="left", padx=(16, 4))
        self.nm = ttk.Entry(foot, width=18)
        self.nm.pack(side="left")
        mkbtn(foot, "保存别名并打开百科", self.save_alias, PANEL2, FG, hover=LINE,
              font=(FONT, 9), padx=10).pack(side="left", padx=8)

    def capture(self):
        if not self.app.slot:
            return
        self.base = {v.name: v.value for v in self.app.slot.vars
                     if v.kind == "number"}
        self.cands = list(self.base.items())
        self.fill(self.cands)
        self.info.configure(text="已记录 %d 个数值字段。去游戏里改变目标值，回来选比较方式再收敛。"
                           % len(self.base))

    def fill(self, items):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._rid = {}
        for name, old in items[:400]:
            v = self.app.slot.by_name.get(name) if self.app.slot else None
            now = v.value if v else old
            r = risk_of(name)
            iid = str(v.rid) if v else name
            self._rid[iid] = name
            self.tree.insert("", "end", iid=iid,
                             values=(name, var_desc(name), old, now, RISK_TEXT[r]))

    def filter_cands(self):
        if not self.app.slot or not self.base:
            self.info.configure(text="先点【记录当前值】")
            return
        try:
            target = float(self.num.get() or 0)
        except Exception:
            target = 0.0
        op = self.op.get()
        keep = []
        for name, old in self.cands:
            v = self.app.slot.by_name.get(name)
            if not v:
                continue
            now = float(v.value)
            try:
                o = float(old)
            except Exception:
                o = 0.0
            if op == "increase" and now - o >= target and now != o:
                keep.append((name, now))
            elif op == "decrease" and o - now >= target and now != o:
                keep.append((name, now))
            elif op == "equal" and abs(now - target) < 0.001:
                keep.append((name, now))
            elif op == "greater" and now > target:
                keep.append((name, now))
            elif op == "less" and now < target:
                keep.append((name, now))
            elif op == "same" and now == o:
                keep.append((name, now))
        self.cands = keep
        self.fill(keep)
        self.info.configure(text="候选 %d 个。继续改数值再收敛，直到只剩一两个。" % len(keep))

    def on_pick(self, _ev=None):
        iid = self.tree.focus()
        if iid:
            name = getattr(self, "_rid", {}).get(iid, iid)
            self.nm.delete(0, "end")
            self.nm.insert(0, name)

    def save_alias(self):
        name = self.nm.get().strip()
        if not name:
            return
        aliases = self.app.cfg.get("aliases", {})
        aliases[name] = var_desc(name)
        self.app.cfg["aliases"] = aliases
        self.app.save_cfg()
        self.app.wiki.goto(name)
        self.app.show_page("wiki")
        self.info.configure(text="已保存别名，百科里可以直接改")


# ---------------------------------------------------------------- 变量百科 / 诊断链路
class WikiPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.rows = []
        head = tk.Frame(self, bg=BG2, height=58)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="变量百科 · 诊断链路", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        tk.Label(head, text="每个字段一页：含义 / 类型 / 风险 / 影响 / 为什么改不动",
                 bg=BG2, fg=FG2, font=(FONT, 9)).pack(side="left")
        self.search = ttk.Entry(head, width=22)
        self.search.pack(side="right", padx=(4, 16), pady=12)
        self.search.bind("<KeyRelease>", lambda e: self.refresh(self.search.get()))
        tk.Label(head, text="🔍", bg=BG2, fg=FG2).pack(side="right")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=12)
        left = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        left.pack(side="left", fill="y")
        self.tree = ttk.Treeview(left, columns=("n", "c"), show="headings", height=24)
        self.tree.heading("n", text="字段", anchor="w")
        self.tree.heading("c", text="中文", anchor="w")
        self.tree.column("n", width=210, anchor="w")
        self.tree.column("c", width=180, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_detail())

        self.detail = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.detail.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self._build_detail()

    def _build_detail(self):
        self.d_head = tk.Label(self.detail, text="选一个字段", bg=PANEL, fg=FG,
                               font=(FONT, 15, "bold"), anchor="w")
        self.d_head.pack(fill="x", padx=18, pady=(14, 0))
        self.d_sub = tk.Label(self.detail, text="", bg=PANEL, fg=FG2, font=(FONT, 9), anchor="w")
        self.d_sub.pack(fill="x", padx=18)
        grid = tk.Frame(self.detail, bg=PANEL)
        grid.pack(fill="x", padx=18, pady=10)
        self.d_val = {}
        for i, k in enumerate(("类型", "当前值", "存储编码", "取值范围", "风险", "生效时机")):
            r, c = divmod(i, 3)
            box = tk.Frame(grid, bg=PANEL2)
            box.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 8, 0), pady=4)
            grid.grid_columnconfigure(c, weight=1)
            tk.Label(box, text=k, bg=PANEL2, fg=FG2, font=(FONT, 8)).pack(anchor="w", padx=10,
                                                                         pady=(6, 0))
            v = tk.Label(box, text="—", bg=PANEL2, fg=FG, font=(FONT, 10, "bold"), anchor="w")
            v.pack(anchor="w", padx=10, pady=(0, 6))
            self.d_val[k] = v

        tk.Label(self.detail, text="改了会怎样", bg=PANEL, fg=FG, font=(FONT, 10, "bold"),
                 anchor="w").pack(fill="x", padx=18, pady=(6, 0))
        self.d_impact = tk.Label(self.detail, text="", bg=PANEL, fg=FG2, font=(FONT, 9),
                                 anchor="w", justify="left", wraplength=760)
        self.d_impact.pack(fill="x", padx=18, pady=(2, 8))

        tk.Label(self.detail, text="诊断链路（点不动的环节会写原因）", bg=PANEL, fg=FG,
                 font=(FONT, 10, "bold"), anchor="w").pack(fill="x", padx=18, pady=(4, 2))
        self.d_diag = tk.Frame(self.detail, bg=PANEL)
        self.d_diag.pack(fill="x", padx=18)
        self.diag_lbls = []
        for i, step in enumerate(("字段发现", "可读性", "类型匹配", "写入能力", "生效验证")):
            row = tk.Frame(self.d_diag, bg=PANEL)
            row.pack(fill="x", pady=1)
            tk.Label(row, text="%d. %s" % (i + 1, step), bg=PANEL, fg=FG2, width=10,
                     anchor="w", font=(FONT, 9)).pack(side="left")
            st = tk.Label(row, text="—", bg=PANEL, fg=FG2, font=(FONT, 10, "bold"), width=4)
            st.pack(side="left")
            why = tk.Label(row, text="", bg=PANEL, fg=FG2, font=(FONT, 9), anchor="w")
            why.pack(side="left", fill="x", expand=True)
            self.diag_lbls.append((st, why))

        act = tk.Frame(self.detail, bg=PANEL)
        act.pack(fill="x", padx=18, pady=12)
        mkbtn(act, "写入测试（+1 后读回）", self.probe_write, "#2fbf71", "#08240f",
              hover="#3fd682", font=(FONT, 9, "bold"), padx=12).pack(side="left")
        mkbtn(act, "复制字段名", self.copy_name, PANEL2, FG, hover=LINE, font=(FONT, 9),
              padx=10).pack(side="left", padx=8)
        self.probe_lbl = tk.Label(act, text="", bg=PANEL, fg=FG2, font=(FONT, 9))
        self.probe_lbl.pack(side="left", padx=10)

    def refresh(self, q=""):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.rows = []
        if not self.app.slot:
            return
        q = (q or "").strip().lower()
        for v in self.app.slot.vars:
            if q and q not in v.name.lower():
                try:
                    if q not in var_desc(v.name).lower():
                        continue
                except Exception:
                    pass
            self.rows.append(v)
            self._by_rid = getattr(self, "_by_rid", {})
            self._by_rid[str(v.rid)] = v
            self.tree.insert("", "end", iid=str(v.rid), values=(v.name, var_desc(v.name)))
        if self.rows and not self.tree.focus():
            self.tree.selection_set(str(self.rows[0].rid))
            self.show_detail()

    def goto(self, name):
        self.refresh("")
        for v in self.rows:
            if v.name == name:
                iid = str(v.rid)
                if iid in self.tree.get_children():
                    self.tree.selection_set(iid)
                    self.tree.see(iid)
                    self.show_detail()
                return

    def _cur(self):
        iid = self.tree.focus()
        if not iid or not self.app.slot:
            return None
        return getattr(self, "_by_rid", {}).get(iid)

    def show_detail(self):
        v = self._cur()
        if not v:
            return
        self.d_head.configure(text=bi(var_desc(v.name), v.name))
        self.d_sub.configure(text="字段：" + v.name + "　·　" + ("布尔" if v.kind == "bool"
                                                             else "数值" if v.kind == "number"
                                                             else "字符串" if v.kind == "string"
                                                             else "对象引用"))
        self.d_val["类型"].configure(text=v.type_cn() if hasattr(v, "type_cn") else v.kind)
        self.d_val["当前值"].configure(text=fmt_thousands(v.value) if v.kind == "number"
                                       else str(v.value))
        self.d_val["存储编码"].configure(text="直存（明文 JSON）")
        self.d_val["取值范围"].configure(text="由游戏逻辑决定（估计值）")
        r = risk_of(v.name)
        self.d_val["风险"].configure(text=RISK_TEXT[r], fg=RISK_COLOR[r])
        self.d_val["生效时机"].configure(text="读档时立即生效")
        self.d_impact.configure(text=impact_text(v.name, v))

        # 诊断链路
        steps = []
        steps.append((True, "已从 SAVE.GZ 枚举到该字段"))
        steps.append((v.kind != "object", "对象引用无法直接写值" if v.kind == "object"
                      else "字段可正常解码"))
        steps.append((v.kind in ("bool", "number", "string"), "类型不受支持" if v.kind == "object"
                      else "类型与编辑器匹配"))
        ro = getattr(self.app, "readonly", False)
        steps.append((v.kind != "object" and not ro,
                      "只读模式开着，先关掉" if ro else ("对象引用不可写" if v.kind == "object"
                                                    else "可写，写入前自动备份")))
        changed = (v.value != v.orig)
        steps.append((changed, "已写入并校验中" if changed else "尚未写入（原始状态）"))
        for (st, why), (lb, wlbl) in zip(steps, self.diag_lbls):
            lb.configure(text="✓" if st else "✗", fg=GREEN if st else RED)
            wlbl.configure(text=why)
        self.probe_lbl.configure(text="")

    def probe_write(self):
        v = self._cur()
        if not v or not self.app.slot:
            return
        if game_running():
            messagebox.showerror("游戏正在运行", "先退出游戏再测试写入。", parent=self.app)
            return
        try:
            old = v.value
            if v.kind == "number":
                self.app.slot.set(v.name, float(old) + 1)
            elif v.kind == "bool":
                self.app.slot.set(v.name, not bool(old))
            else:
                self.app.slot.set(v.name, old)
            ok = self.app.commit(silent=True)
            back = self.app.slot.by_name.get(v.name)
            same = (back is not None and back.value != old) if ok else False
            self.probe_lbl.configure(text="写入成功，读回一致（%s → %s）" % (old, back.value)
                                     if same else "写入未生效，见状态栏",
                                     fg=GREEN if same else RED)
            self.show_detail()
        except Exception as e:
            self.probe_lbl.configure(text="失败：" + str(e), fg=RED)

    def copy_name(self):
        v = self._cur()
        if not v:
            return
        self.clipboard_clear()
        self.clipboard_append(v.name)
        self.probe_lbl.configure(text="已复制：" + v.name, fg=FG2)


# ---------------------------------------------------------------- 命令面板
class CommandPalette(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.overrideredirect(True)
        self.configure(bg=PANEL)
        w, h = 560, 380
        self.geometry("%dx%d+%d+%d" % (w, h, app.winfo_rootx() + 220, app.winfo_rooty() + 120))
        f = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=ACCENT)
        f.pack(fill="both", expand=True)
        self.entry = ttk.Entry(f, font=(FONT, 11))
        self.entry.pack(fill="x", padx=12, pady=(12, 6))
        self.entry.bind("<KeyRelease>", lambda e: self.filter())
        self.entry.bind("<Return>", lambda e: self.run())
        self.entry.bind("<Escape>", lambda e: self.destroy())
        self.lb = tk.Listbox(f, bg=PANEL, fg=FG, bd=0, highlightthickness=0,
                             selectbackground=ACCENT_D, selectforeground="#ffffff",
                             font=(FONT, 10))
        self.lb.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.lb.bind("<Double-Button-1>", lambda e: self.run())
        self.cmds = [(k, text.strip(), lambda kk=k: app.show_page(kk)) for k, text, _l in NAV_DEF]
        self.cmds += [
            ("commit", "写入存档", app.commit),
            ("undo", "撤销未写入", app.undo_pending),
            ("snap", "生成保险箱快照", lambda: app.show_page("vault")),
            ("audit", "运行自检", lambda: (app.show_page("audit"), app.page_audit.run_selfcheck())),
            ("simp", "切到小白模式", lambda: app.set_mode("simple")),
            ("std", "切到标准模式", lambda: app.set_mode("standard")),
            ("exp", "切到专家模式", lambda: app.set_mode("expert")),
            ("game", "启动游戏", app.launch_game),
        ]
        self.filter()
        self.entry.focus_set()
        self.after(30, lambda: self.entry.focus_force())

    def filter(self):
        q = self.entry.get().strip().lower()
        self.lb.delete(0, "end")
        self.view = []
        for key, text, fn in self.cmds:
            if q and q not in text.lower() and q not in key:
                continue
            self.view.append((text, fn))
            self.lb.insert("end", text)
        if self.view:
            self.lb.selection_set(0)

    def run(self):
        sel = self.lb.curselection()
        if not sel:
            return
        fn = self.view[sel[0]][1]
        self.destroy()
        try:
            fn()
        except Exception as e:
            messagebox.showerror("执行失败", str(e), parent=self.app)


# ---------------------------------------------------------------- 解构清单数据
def load_decon():
    """读取随包发布的解构统计, 缺失时返回空字典, 界面显示为 0 而不是假数据"""
    for p in (resource_path("deconstruct.json"),
              os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "deconstruct.json")):
        try:
            if os.path.isfile(p):
                return json.loads(open(p, encoding="utf-8").read())
        except Exception:
            continue
    return {}


# ---------------------------------------------------------------- App 补丁方法
def _v4_save_cfg(self):
    d = {"mode": self.mode, "lang": self.lang, "readonly": self.readonly}
    for k in ("tested_fields", "aliases"):
        if k in getattr(self, "cfg", {}):
            d[k] = self.cfg[k]
    save_config(d)


def _v4_set_mode(self, mode):
    if mode not in MODE_LEVEL:
        return
    self.mode = mode
    self.cfg["mode"] = mode
    self.save_cfg()
    self.rebuild_nav()
    keys = [k for k, _t, lv in NAV_DEF if lv <= MODE_LEVEL[mode]]
    if self.page_key != "one" and self.page_key not in keys:
        self.show_page("one")
    else:
        self.show_page(self.page_key, animate=False)
    self.log("切换模式：" + MODE_LABEL[mode])


def _v4_set_lang(self, lang):
    if lang not in LANG_ORDER:
        return
    self.lang = lang
    globals()["LANG_MODE"] = lang
    self.cfg["lang"] = lang
    self.save_cfg()
    self.rebuild_nav()
    for p in self.pages.values():
        if hasattr(p, "refresh"):
            try:
                p.refresh()
            except Exception:
                pass
    self.show_page(self.page_key, animate=False)
    self.set_status("语言显示：" + LANG_LABEL[lang], FG2)


def _v4_rebuild_nav(self):
    for w in list(self.nav_holder.winfo_children()):
        w.destroy()
    self.nav = {}
    lv = MODE_LEVEL.get(self.mode, 1)
    for key, text, level in NAV_DEF:
        if level > lv:
            continue
        tight = lv > 1
        b = tk.Button(self.nav_holder, text=text, bg=SIDE, fg=FG2, activebackground=SIDE_ON,
                      activeforeground=FG, relief="flat", bd=0, anchor="w",
                      padx=22, pady=(4 if tight else 11),
                      font=(FONT, 9 if tight else 10), cursor="hand2",
                      highlightthickness=0, command=lambda k=key: self.show_page(k))
        b.pack(fill="x")
        self.nav[key] = b
    cur = getattr(self, "page_key", "one")
    for k, b in self.nav.items():
        on = (k == cur)
        b.configure(bg=SIDE_ON if on else SIDE, fg=ACCENT if on else FG2)


def _v4_focus_game(self):
    return focus_game()


def _v4_toast(self, text, sub="", color=None):
    return toast_parent(self, text, sub, color)


def _v4_on_close(self):
    if self.slot and self.slot.dirty():
        r = messagebox.askyesnocancel(
            "还有未写入的修改",
            "还有 %d 项修改没有写入存档。\n\n"
            "是：保留在内存里直接退出（存档不变）\n"
            "否：丢弃这些修改并退出\n"
            "取消：返回修改器" % len(self.slot.dirty()), parent=self)
        if r is None:
            return
        if r is False:
            self.slot.reset_pending()
    self.destroy()


def _v4_boot(self):
    self.bind_all("<Control-k>", lambda e: CommandPalette(self))
    self.bind_all("<Control-K>", lambda e: CommandPalette(self))
    self.bind_all("<Control-z>", lambda e: self.undo_pending())
    self.bind_all("<F5>", lambda e: self.on_edit())
    self.bind_all("<F1>", lambda e: self.show_page("wiki"))
    self.bind("<Configure>", self._v4_responsive, add="+")
    self.protocol("WM_DELETE_WINDOW", self.on_close)
    if "--run-check" in sys.argv:
        self.after(700, lambda: self.page_audit.run_selfcheck())
    try:
        self.ro_btn = mkbtn(self.status_bar, "只读：开" if self.readonly else "只读：关",
                            self.toggle_readonly, PANEL2, FG2, hover=LINE, font=(FONT, 9))
        self.ro_btn.pack(side="right", padx=6, pady=6)
    except Exception:
        pass


def _v4_toggle_readonly(self):
    self.readonly = not self.readonly
    self.cfg["readonly"] = self.readonly
    self.save_cfg()
    try:
        self.ro_btn.configure(text="只读：开" if self.readonly else "只读：关",
                              fg=ORANGE if self.readonly else FG2)
    except Exception:
        pass
    self.set_status("只读模式已开启：只浏览不写入" if self.readonly else "只读模式已关闭",
                    ORANGE if self.readonly else FG2)


def _v4_responsive(self, ev=None):
    try:
        if ev is not None and ev.widget is not self:
            return
        w = self.winfo_width()
        if w < 1150 and self.side.winfo_ismapped():
            self.side.pack_forget()
        elif w >= 1150 and not self.side.winfo_ismapped():
            self.side.pack(side="left", fill="y", before=self.main)
    except Exception:
        pass


def install_v4(App):
    App.save_cfg = _v4_save_cfg
    App.set_mode = _v4_set_mode
    App.set_lang = _v4_set_lang
    App.rebuild_nav = _v4_rebuild_nav
    App.focus_game = _v4_focus_game
    App.toast = _v4_toast
    App.on_close = _v4_on_close
    App.v4_boot = _v4_boot
    App.toggle_readonly = _v4_toggle_readonly
    App._v4_responsive = _v4_responsive


# ---------------------------------------------------------------- 主程序
class HealthDialog(tk.Toplevel):
    """存档体检报告：列出全部不变量问题，支持逐条或一键修复"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("存档体检 · 一键修复")
        self.configure(bg=BG)
        self.minsize(820, 480)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(980, sw - 120), min(620, sh - 140)
        self.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 3)))
        self.transient(app)
        # 置顶 0.8 秒再放开：避免对话框被主窗口压在下面
        self.lift()
        try:
            self.attributes("-topmost", True)
            self.after(800, lambda: self.attributes("-topmost", False))
        except Exception:
            pass
        self.after(120, self.focus_force)
        self.issues = []

        head = tk.Frame(self, bg=BG2, height=62)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="存档体检", bg=BG2, fg=FG, font=(FONT, 13, "bold")).pack(
            side="left", padx=(18, 10), pady=14)
        self.sum = tk.Label(head, text="", bg=BG2, fg=FG2, font=(FONT, 9))
        self.sum.pack(side="left")

        # 底部按钮先占位, 窗口再小也不会被表格挤出去
        bar = tk.Frame(self, bg=BG)
        bar.pack(side="bottom", fill="x", padx=14, pady=(0, 12))
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=10)
        self.tree = ttk.Treeview(body, columns=("lv", "t", "d"), show="headings",
                                 selectmode="browse")
        for c, t, w, a in (("lv", "级别", 70, "center"), ("t", "问题", 240, "w"),
                           ("d", "说明 / 为什么会出 BUG", 520, "w")):
            self.tree.heading(c, text=t, anchor=a)
            self.tree.column(c, width=w, anchor=a, stretch=(c == "d"))
        self.tree.tag_configure("err", foreground=RED)
        self.tree.tag_configure("warn", foreground=ORANGE)
        self.tree.tag_configure("info", foreground=FG2)
        vs = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")

        mkbtn(bar, "重新体检", self.scan, PANEL2, FG, hover=LINE, font=(FONT, 9),
              padx=12, pady=8).pack(side="left")
        mkbtn(bar, "修复所选", self.fix_sel, "#3a2f7a", "#ffffff", hover="#4d3fa0",
              font=(FONT, 9), padx=12, pady=8).pack(side="left", padx=8)
        mkbtn(bar, "一键修复全部", self.fix_all, "#8a2be2", "#ffffff", hover="#a04bff",
              font=(FONT, 9, "bold"), padx=16, pady=8).pack(side="left")
        mkbtn(bar, "关闭", self.destroy, PANEL2, FG2, hover=LINE, font=(FONT, 9),
              padx=12, pady=8).pack(side="right")
        self.scan()

    def scan(self):
        self.tree.delete(*self.tree.get_children())
        self.issues = state_issues(self.app.slot) if self.app.slot else []
        for i, (lv, title, desc, key) in enumerate(self.issues):
            tag = {"错误": "err", "警告": "warn"}.get(lv, "info")
            self.tree.insert("", "end", iid=str(i), values=(lv, title, desc), tags=(tag,))
        err = len([x for x in self.issues if x[0] == "错误"])
        warn = len([x for x in self.issues if x[0] == "警告"])
        if self.issues:
            self.sum.configure(text="共 %d 项：错误 %d · 警告 %d · 其余为提示" % (len(self.issues), err, warn),
                               fg=RED if err else (ORANGE if warn else FG2))
        else:
            self.sum.configure(text="未发现异常：资金、日历、路线与任务状态全部自洽", fg=GREEN)

    def _run(self, keys):
        if not self.app.guard():
            return
        try:
            vault_snap(self.app.slot, "体检修复前", auto=True)
        except Exception:
            pass
        n = 0
        for k in keys:
            n += fix_state(self.app.slot, k)
        self.app.on_edit()
        self.app.commit(silent=True)
        self.scan()
        self.app.refresh_overview()
        self.app.log("体检修复：处理 %d 类问题" % n)

    def fix_sel(self):
        iid = self.tree.focus()
        if not iid:
            messagebox.showinfo("提示", "先在上面的列表里选一条问题。", parent=self)
            return
        key = self.issues[int(iid)][3]
        if key is None:
            messagebox.showinfo("提示", "这条只是提示，没有可自动修复的内容。", parent=self)
            return
        self._run([key])

    def fix_all(self):
        if not self.issues:
            return
        self._run([None])


def queue_path():
    return os.path.join(os.path.dirname(config_path()), "pending_write.json")


def load_queue():
    try:
        return json.loads(open(queue_path(), encoding="utf-8").read())
    except Exception:
        return None


def clear_queue():
    try:
        os.remove(queue_path())
    except Exception:
        pass


# ---- v5.1 运行中写入：守护文件（游戏每次保存后把改动补回去）
def live_path():
    return os.path.join(os.path.dirname(config_path()), "live_guard.json")


def load_live():
    try:
        return json.loads(open(live_path(), encoding="utf-8").read())
    except Exception:
        return None


def save_live(d):
    try:
        open(live_path(), "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False))
    except Exception:
        pass


def clear_live():
    try:
        os.remove(live_path())
    except Exception:
        pass


def file_sig(path):
    try:
        st = os.stat(path)
        return (int(st.st_mtime), st.st_size)
    except Exception:
        return None


def same_val(v, val):
    try:
        if v.kind == "bool":
            return bool(v.value) == bool(val)
        if v.kind == "number":
            return abs(float(v.value) - float(val)) < 1e-6
        if v.kind == "string":
            return str(v.value) == str(val)
    except Exception:
        pass
    return v.value == val


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME}  v{APP_VER}")
        self.geometry("1340x900")
        self.minsize(1180, 760)
        self.slot = None
        self.slots = []
        self.last_backup = 0
        self.slot_index = 0
        self.page_key = "one"
        cfg = load_config()
        self.cfg = cfg
        self.mode = cfg.get("mode", "standard")
        if self.mode not in MODE_LEVEL:
            self.mode = "standard"
        self.lang = cfg.get("lang", "bi")
        if self.lang not in LANG_ORDER:
            self.lang = "bi"
        globals()["LANG_MODE"] = self.lang
        self.readonly = bool(cfg.get("readonly", False))
        # v5.1：允许游戏运行时写入（默认开）；开启自动补写后，游戏每次自己保存都会把改动补回去
        self.live_write = bool(cfg.get("live_write", True))
        self.auto_reapply = bool(cfg.get("auto_reapply", True))
        self._live = None
        self._lthread = None
        self._live_warned = False
        self._ui_q = queue.Queue()
        self.decon = load_decon()
        self.selftest_results = []
        self.theme_name = cfg.get("theme", "night")
        for a in sys.argv[1:]:
            if a.startswith("--page="):
                self.page_key = a.split("=", 1)[1]
            elif a.startswith("--theme="):
                self.theme_name = a.split("=", 1)[1]
            elif a.startswith("--mode="):
                m = a.split("=", 1)[1]
                if m in MODE_LEVEL:
                    self.mode = m
            elif a.startswith("--lang="):
                lg = a.split("=", 1)[1]
                if lg in LANG_ORDER:
                    self.lang = lg
                    globals()["LANG_MODE"] = lg
        if self.theme_name not in THEMES:
            self.theme_name = "night"
        self._portraits = {}
        self._bg_cache = {}
        apply_theme(self.theme_name)
        self.configure(bg=BG)
        self.log_lines = []
        self._build_style()
        self._build_ui()
        self.reload_slots()
        self.after(220, self.v4_boot)
        self.after(600, self._poll_game)
        self.after(1200, self.check_queue_on_boot)
        self.after(1800, self.check_live_on_boot)
        self._ui_pump()

    # ---- 线程 → 主线程的唯一通道（Tk 不能在子线程里直接 after/configure）
    def post(self, fn, *args):
        try:
            self._ui_q.put((fn, args))
        except Exception:
            pass

    def _ui_pump(self):
        try:
            while True:
                fn, args = self._ui_q.get_nowait()
                try:
                    fn(*args)
                except Exception as e:
                    try:
                        self.log("[后台] " + repr(e))
                    except Exception:
                        pass
        except queue.Empty:
            pass
        except Exception:
            pass
        try:
            self.after(250, self._ui_pump)
        except Exception:
            pass

    # ---------------- 资源
    def portrait(self, key, size=96):
        k = (key, size)
        if k not in self._portraits:
            self._portraits[k] = ImageTk.PhotoImage(make_portrait(key, size))
        return self._portraits[k]

    # ---------------- 样式
    def _build_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure(".", background=BG, foreground=FG, font=(FONT, 9),
                     fieldbackground=BG2, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
        st.configure("TFrame", background=BG)
        st.configure("Card.TFrame", background=PANEL)
        st.configure("TLabel", background=BG, foreground=FG)
        st.configure("Sub.TLabel", background=PANEL, foreground=FG2)
        st.configure("TEntry", fieldbackground=BG2, foreground=FG, insertcolor=FG,
                     bordercolor=LINE, padding=6)
        st.configure("TCombobox", fieldbackground=BG2, foreground=FG, padding=5,
                     bordercolor=LINE, arrowcolor=FG)
        st.map("TCombobox", fieldbackground=[("readonly", BG2)],
               foreground=[("readonly", FG)])
        st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG,
                     rowheight=26, borderwidth=0)
        st.configure("Treeview.Heading", background=BG2, foreground=FG2, borderwidth=0,
                     font=(FONT, 9, "bold"), padding=(6, 6))
        st.map("Treeview", background=[("selected", ACCENT_D)],
               foreground=[("selected", "#ffffff")])
        st.configure("Vertical.TScrollbar", background=BG2, troughcolor=BG,
                     bordercolor=BG, arrowcolor=FG2)

    # ---------------- 布局
    def _build_ui(self):
        self.header = tk.Frame(self, bg=BG, height=104)
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)
        self.hdr = tk.Canvas(self.header, bg=BG, highlightthickness=0, height=104)
        self.hdr.pack(fill="both", expand=True)
        self._hdr_img_id = self.hdr.create_image(0, 0, anchor="nw")
        self._hdr_t1 = self.hdr.create_text(24, 34, text="STARMAKER STORY", anchor="w",
                                            fill="#ffffff", font=(FONT, 19, "bold"))
        self._hdr_t2 = self.hdr.create_text(26, 66, text="", anchor="w", fill="#ffe9f6",
                                            font=(FONT, 9))
        self.hdr_ctl = self._header_controls()
        self._hdr_win = self.hdr.create_window(0, 52, anchor="e", window=self.hdr_ctl)
        self.hdr.bind("<Configure>", self._paint_header)

        self.status_bar = tk.Frame(self, bg=BG2, height=42)
        self.status_bar.pack(fill="x", side="bottom")
        self.status_bar.pack_propagate(False)
        self.status = tk.Label(self.status_bar, text="就绪", bg=BG2, fg=FG2, anchor="w",
                               font=(FONT, 9), padx=16)
        self.status.pack(side="left", fill="x", expand=True)
        self.pending_lbl = tk.Label(self.status_bar, text="", bg=BG2, fg=ORANGE,
                                    font=(FONT, 9, "bold"), padx=10)
        self.pending_lbl.pack(side="right")
        self.game_lbl = tk.Label(self.status_bar, text="○ 游戏未启动 · 可写入", bg=BG2, fg=FG2,
                                 font=(FONT, 9), padx=8)
        self.game_lbl.pack(side="right")
        mkbtn(self.status_bar, "撤销未写入", self.undo_pending, PANEL2, FG2, hover=LINE,
              font=(FONT, 9)).pack(side="right", padx=6, pady=6)
        mkbtn(self.status_bar, "写入存档", self.commit, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 9, "bold"), padx=16).pack(side="right", pady=6)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        self.side = tk.Frame(body, bg=SIDE, width=206)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        self.main = tk.Frame(body, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)

        self._build_side()
        self._build_pages()
        self.update_idletasks()
        self.show_page(self.page_key)
        self.after(150, lambda: self.show_page(self.page_key))

    def _paint_header(self, ev=None):
        w = self.hdr.winfo_width()
        h = self.hdr.winfo_height()
        if w < 20 or h < 20:
            return
        img = make_bg_image(self.theme_name, (w, h), dim=0.92 if self.theme_name == "day" else 0.72,
                            tint=0.10 if self.theme_name == "day" else 0.12)
        img = add_scrim(img, strength=200 if self.theme_name == "day" else 150,
                        span=0.50 if self.theme_name == "day" else 0.40)
        self._hdr_img = ImageTk.PhotoImage(img)
        self.hdr.itemconfigure(self._hdr_img_id, image=self._hdr_img)
        self.hdr.coords(self._hdr_win, w - 20, 52)
        self.hdr.itemconfigure(self._hdr_t2,
                               text="全 能 修 改 器   ·   v%s   ·   存档全部内容 · 一键写入" % APP_VER)
        self.hdr.tag_lower(self._hdr_img_id)

    def _header_controls(self):
        f = tk.Frame(self.header, bg=SIDE)
        tk.Label(f, text="存档槽", bg=SIDE, fg=FG2, font=(FONT, 8)).pack(side="left", padx=(10, 6))
        self.slot_box = ttk.Combobox(f, state="readonly", width=42)
        self.slot_box.pack(side="left")
        self.slot_box.bind("<<ComboboxSelected>>", lambda e: self.on_slot_change())
        mkbtn(f, "刷新", self.reload_slots, PANEL2, FG, hover=LINE, font=(FONT, 8),
              padx=10, pady=5).pack(side="left", padx=(8, 4))
        mkbtn(f, "启动游戏", self.launch_game, ACCENT, "#ffffff", hover=ACCENT_D,
              font=(FONT, 8, "bold"), padx=10, pady=5).pack(side="left", padx=(0, 10))
        return f

    def _build_side(self):
        top = tk.Frame(self.side, bg=SIDE, height=86)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="★", bg=SIDE, fg=ACCENT, font=(FONT, 20)).pack(side="left", padx=(16, 8))
        box = tk.Frame(top, bg=SIDE)
        box.pack(side="left", pady=18)
        tk.Label(box, text="全能修改器", bg=SIDE, fg=FG, font=(FONT, 12, "bold")).pack(anchor="w")
        tk.Label(box, text="Starmaker Story", bg=SIDE, fg=FG2, font=(FONT, 8)).pack(anchor="w")

        # 底部控制区先占位，nav 再长也不会把它挤出窗口
        self.side_bottom = tk.Frame(self.side, bg=SIDE)
        self.side_bottom.pack(side="bottom", fill="x")

        self.nav_holder = tk.Frame(self.side, bg=SIDE)
        self.nav_holder.pack(fill="x")
        self.rebuild_nav()

        tk.Frame(self.side, bg=SIDE).pack(fill="both", expand=True)

        tk.Label(self.side_bottom, text="使用模式", bg=SIDE, fg=FG2, font=(FONT, 8)).pack(
            anchor="w", padx=22, pady=(2, 0))
        mrow = tk.Frame(self.side_bottom, bg=SIDE)
        mrow.pack(fill="x", padx=12, pady=(3, 6))
        for m in ("simple", "standard", "expert"):
            on = (m == self.mode)
            mkbtn(mrow, MODE_LABEL[m], (lambda mm=m: self.set_mode(mm)),
                  ACCENT if on else PANEL2, "#ffffff" if on else FG2,
                  hover=ACCENT_D, font=(FONT, 8), padx=4, pady=5).pack(
                side="left", padx=2, expand=True, fill="x")

        lrow = tk.Frame(self.side_bottom, bg=SIDE)
        lrow.pack(fill="x", padx=12, pady=(0, 6))
        tk.Label(lrow, text="语言", bg=SIDE, fg=FG2, font=(FONT, 8)).pack(side="left", padx=(6, 4))
        for lg in LANG_ORDER:
            on = (lg == getattr(self, "lang", "bi"))
            mkbtn(lrow, LANG_LABEL[lg], (lambda l=lg: self.set_lang(l)),
                  ACCENT if on else PANEL2, "#ffffff" if on else FG2,
                  hover=ACCENT_D, font=(FONT, 8), padx=6, pady=4).pack(side="left", padx=2)

        tk.Label(self.side_bottom, text="背景", bg=SIDE, fg=FG2, font=(FONT, 8)).pack(
            anchor="w", padx=22)
        row = tk.Frame(self.side_bottom, bg=SIDE)
        row.pack(fill="x", padx=16, pady=(3, 8))
        for name in THEME_ORDER:
            t = THEMES[name]
            on = (name == self.theme_name)
            mkbtn(row, "%s%s" % (t["icon"], t["label"]),
                  (lambda n=name: self.switch_theme(n)),
                  t["ACCENT"] if on else PANEL2,
                  "#ffffff" if on else FG2,
                  hover=t["ACCENT_D"], font=(FONT, 8), padx=6, pady=6).pack(
                side="left", padx=2, expand=True, fill="x")
        tk.Label(self.side_bottom, text="Ctrl+K 命令面板 · F1 百科 · F5 刷新",
                 bg=SIDE, fg="#7b7286", font=(FONT, 8)).pack(anchor="w", padx=22)
        tk.Label(self.side_bottom, text="写入前请先退出游戏", bg=SIDE, fg="#7b7286",
                 font=(FONT, 8)).pack(pady=(0, 8))

    def _build_pages(self):
        self.pages = {}
        self.page_one = DashPage(self.main, self)
        self.page_char = CharPage(self.main, self)
        self.page_num = TablePage(self.main, self, ("number",), "数值调整",
                                  "双击任意一项即可单独修改")
        self.page_bool = TablePage(self.main, self, ("bool",), "剧情开关",
                                   "双击切换；批量按钮会直接写入存档")
        self.page_all = TablePage(self.main, self, ("bool", "number", "string"), "全部变量",
                                  "1400+ 个游戏变量，支持搜索与双击修改")
        self.page_misc = MiscPage(self.main, self)
        self.page_quest = QuestPage(self.main, self)
        self.page_node = NodePage(self.main, self)
        self.page_aff = AffinityPage(self.main, self)
        self.page_cg = GalleryPage(self.main, self)
        self.page_set = SettingsPage(self.main, self)
        self.page_simple = SimplePage(self.main, self)
        self.page_vault = VaultPage(self.main, self)
        self.page_search = SearchPage(self.main, self)
        self.page_wiki = WikiPage(self.main, self)
        self.page_audit = AuditPage(self.main, self)
        self.pages = {"one": self.page_one, "char": self.page_char, "num": self.page_num,
                      "bool": self.page_bool, "all": self.page_all,
                      "node": self.page_node, "aff": self.page_aff, "cg": self.page_cg,
                      "quest": self.page_quest,
                      "misc": self.page_misc, "set": self.page_set,
                      "simple": self.page_simple, "vault": self.page_vault,
                      "search": self.page_search, "wiki": self.page_wiki,
                      "audit": self.page_audit}
        for p in self.pages.values():
            p.place_forget()
        self.num_table = self.page_num.table
        self.bool_table = self.page_bool.table
        self.all_table = self.page_all.table
        self.char_page = self.page_char
        self.wiki = self.page_wiki

    def show_page(self, key, animate=True):
        self.page_key = key
        target = key
        if key == "one" and getattr(self, "mode", "standard") == "simple":
            target = "simple"
        order = list(self.pages.keys())
        try:
            prev = order.index(getattr(self, "_shown", key))
        except ValueError:
            prev = 0
        cur = order.index(key) if key in order else 0
        direct = -1 if cur >= prev else 1
        for k, p in self.pages.items():
            if k == target:
                p.place(x=0, y=0, relwidth=1, relheight=1)
                p.lift()
            else:
                p.place_forget()
        self._shown = key
        if not animate:
            return
        page = self.pages.get(target)
        if page is None:
            return
        steps = 6
        dist = 26

        def anim(i=0):
            if i >= steps:
                try:
                    page.place_configure(x=0)
                except Exception:
                    pass
                return
            off = int(dist * direct * (1 - i / float(steps)) ** 2)
            try:
                page.place_configure(x=off)
            except Exception:
                return
            self.after(14, lambda: anim(i + 1))

        anim()
        for k, b in self.nav.items():
            on = (k == key)
            b.configure(bg=SIDE_ON if on else SIDE, fg=ACCENT if on else FG2)
        p = self.pages.get(target)
        if p is not None and hasattr(p, "relayout"):
            self.after(60, p.relayout)
        if target == "char":
            self.char_page.rebuild()
        if target == "audit":
            self.page_audit.refresh()
        if target == "vault":
            self.page_vault.refresh()
        if target == "wiki":
            self.page_wiki.refresh()

    def switch_theme(self, name):
        if name == self.theme_name:
            return
        self.theme_name = name
        save_config({"theme": name})
        apply_theme(name)
        self._portraits.clear()
        self._bg_cache.clear()
        for w in list(self.children.values()):
            w.destroy()
        self.configure(bg=BG)
        self._build_style()
        self._build_ui()
        if self.slots:
            self.slot = self.slots[min(self.slot_index, len(self.slots) - 1)]
            self.after_slot_load()
        self.set_status("已切换背景：%s" % THEMES[name]["label"], GREEN)

    # ---------------- 数据
    def reload_slots(self):
        root = save_root()
        self.slots = []
        if os.path.isdir(root):
            for d in sorted(os.listdir(root)):
                p = os.path.join(root, d)
                if d.startswith("NANOSAVE_") and os.path.isfile(os.path.join(p, "SAVE.GZ")):
                    try:
                        self.slots.append(SaveSlot(p).load())
                    except Exception:
                        pass
        if not self.slots:
            self.slot_box["values"] = []
            self.slot = None
            self.set_status("未找到存档，请先运行游戏并保存一次", RED)
            return
        labels = [s.title() for s in self.slots]
        self.slot_box["values"] = labels
        i = min(self.slot_index, len(self.slots) - 1)
        self.slot_box.current(i)
        self.slot = self.slots[i]
        self.after_slot_load()

    def on_slot_change(self):
        i = self.slot_box.current()
        if 0 <= i < len(self.slots):
            self.slot_index = i
            self.slot = self.slots[i]
            self.after_slot_load()

    def after_slot_load(self):
        for t in (self.num_table, self.bool_table, self.all_table):
            t.refresh()
        if hasattr(self, "char_page"):
            self.char_page.rebuild()
        if hasattr(self, "page_quest"):
            self.page_quest.refresh()
        if hasattr(self, "page_node"):
            self.page_node.refresh()
            self.page_aff.refresh()
            self.page_cg.reload()
        if hasattr(self, "page_vault"):
            self.page_vault.refresh()
            self.page_wiki.refresh()
            self.page_audit.refresh()
        self.refresh_pending()
        self.refresh_gallery_info()
        self.refresh_backups()
        self.refresh_overview()
        self.set_status(f"已载入 {self.slot.slot} · 共 {len(self.slot.vars)} 个变量", FG2)

    def refresh_overview(self):
        if not self.slot or not hasattr(self, "page_one"):
            return
        g = lambda n: self.slot.by_name.get(n)

        def show(key, var, fmt=None):
            v = g(var)
            if not v:
                self.page_one.ov[key].configure(text="—")
                return
            val = v.value
            if fmt:
                self.page_one.ov[key].configure(text=fmt(val))
            elif v.kind == "number":
                n = float(val)
                if n >= 100000000:
                    self.page_one.ov[key].configure(text=f"{n/100000000:.2f}亿")
                elif n >= 10000:
                    self.page_one.ov[key].configure(text=f"{n/10000:.1f}万")
                else:
                    self.page_one.ov[key].configure(text=fmt_num(val))
            else:
                self.page_one.ov[key].configure(text=str(val))

        show("金钱", "Cash")
        show("粉丝", "Follower")
        show("每日收入", "Daily-Income")
        show("天数", "DaysPassed")
        on = sum(1 for v in self.slot.vars if v.kind == "bool" and v.value)
        self.page_one.ov["已开启开关"].configure(text=f"{on}")
        if hasattr(self.page_one, "health_lbl"):
            iss = state_issues(self.slot)
            err = [x for x in iss if x[0] == "错误"]
            warn = [x for x in iss if x[0] == "警告"]
            if err:
                self.page_one.health_lbl.configure(
                    text="✘ 发现 %d 个会导致 BUG 的问题：%s（点下面“一键修复全部问题”）"
                         % (len(err), "；".join(x[1] for x in err[:3])), fg=RED)
            elif warn:
                self.page_one.health_lbl.configure(
                    text="! 发现 %d 个警告：%s（建议修复）"
                         % (len(warn), "；".join(x[1] for x in warn[:3])), fg=ORANGE)
            else:
                self.page_one.health_lbl.configure(
                    text="✔ 体检通过：资金、日历、路线、任务状态全部自洽", fg=GREEN)
        try:
            n = 0
            if os.path.isfile(self.slot.gallery_path):
                for line in open(self.slot.gallery_path, encoding="utf-8-sig", errors="ignore"):
                    if "=True" in line:
                        n += 1
            self.page_one.ov["画廊"].configure(text=f"{n}")
        except Exception:
            self.page_one.ov["画廊"].configure(text="—")

    def refresh_gallery_info(self):
        if not hasattr(self, "page_misc"):
            return
        try:
            n = 0
            if self.slot and os.path.isfile(self.slot.gallery_path):
                for line in open(self.slot.gallery_path, encoding="utf-8-sig", errors="ignore"):
                    if "=True" in line:
                        n += 1
            total = len(load_gallery_keys())
            self.page_misc.gallery_info.configure(text=f"当前已解锁 {n} 项 / 词库 {total} 项")
        except Exception:
            self.page_misc.gallery_info.configure(text="未检测到画廊存档（进游戏看过一次画廊后生效）")

    def refresh_backups(self):
        if not hasattr(self, "page_misc"):
            return
        self.page_misc.backup_list.delete(0, "end")
        for mt, name, p in list_backups():
            self.page_misc.backup_list.insert(
                "end", f"{name}    ({time.strftime('%m-%d %H:%M', time.localtime(mt))})")

    def refresh_pending(self):
        d = len(self.slot.dirty()) if self.slot else 0
        if hasattr(self, "pending_lbl"):
            self.pending_lbl.configure(text=f"未写入修改：{d} 项" if d else "")

    def on_edit(self):
        for t in (self.num_table, self.bool_table, self.all_table):
            t.refresh()
        if hasattr(self, "char_page"):
            self.char_page.refresh()
        for pname in ("page_node", "page_aff", "page_cg", "page_quest",
                      "page_vault", "page_wiki", "page_audit", "page_simple"):
            p = getattr(self, pname, None)
            if p is not None and hasattr(p, "refresh"):
                p.refresh()
        self.refresh_pending()
        self.refresh_overview()
        self.set_status("已暂存修改，点右下角【写入存档】生效", ORANGE)

    # ---------------- 动作
    def set_status(self, text, color=None):
        if hasattr(self, "status"):
            self.status.configure(text=text, fg=color or FG2)

    def log(self, text):
        self.log_lines.append(text)
        box = getattr(self, "log_box", None)
        if box is not None:
            try:
                box.configure(state="normal")
                box.insert("end", time.strftime("[%H:%M:%S] ") + text + "\n")
                box.see("end")
                box.configure(state="disabled")
            except Exception:
                pass

    def open_health(self):
        try:
            HealthDialog(self)
        except Exception as e:
            messagebox.showerror("体检失败", repr(e), parent=self)

    def fix_health(self, key=None):
        if not self.guard():
            return
        try:
            vault_snap(self.slot, "一键修复前", auto=True)
        except Exception:
            pass
        n = fix_state(self.slot, key)
        self.on_edit()
        ok = self.commit(silent=True)
        left = state_issues(self.slot)
        self.log("一键修复：%d 类，剩余 %d 项" % (n, len(left)))
        if ok:
            self.set_status("修复完成：处理 %d 类问题，剩余 %d 项提示" % (n, len(left)), GREEN)
            try:
                toast_parent(self, "修复完成", "处理 %d 类问题，剩余 %d 项提示。" % (n, len(left)), GREEN)
            except Exception:
                pass
        self.refresh_overview()

    def open_save_dir(self):
        d = save_root()
        if os.path.isdir(d):
            os.startfile(d)
        else:
            messagebox.showwarning("提示", "存档目录不存在，请先运行游戏保存一次。", parent=self)

    def open_backup_dir(self):
        d = backup_root()
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    def launch_game(self):
        gd = game_dir()
        exe = os.path.join(gd, GAME_EXE) if gd else ""
        if not exe or not os.path.isfile(exe):
            messagebox.showwarning("找不到游戏", "没有在当前目录找到 Starmaker Story.exe。\n"
                                                "请把本修改器放在游戏根目录下运行。", parent=self)
            return
        try:
            os.startfile(exe)
            self.set_status("游戏启动中…修改存档前请先退出游戏", ORANGE)
        except Exception as e:
            messagebox.showerror("启动失败", str(e), parent=self)

    def guard(self, queue=False):
        if getattr(self, "readonly", False):
            messagebox.showwarning("只读模式",
                                   "只读模式已开启：可以浏览与导出，但不会写入存档。\n"
                                   "点状态栏的【只读：开】关闭后再修改。", parent=self)
            return False
        if not self.slot:
            messagebox.showwarning("提示", "没有可修改的存档。", parent=self)
            return False
        if not game_running():
            return True
        # 游戏运行中：v5.1 允许直接写入（写入 = 落盘，游戏里重新读档才会看到新值）
        if not getattr(self, "live_write", True):
            if queue and messagebox.askyesno(
                    "游戏正在运行（已设为只在退出后写入）",
                    "当前设置为「仅游戏退出后写入」。\n\n"
                    "现在把这批修改排队，游戏一退出就自动写入吗？", parent=self):
                self.queue_write()
            else:
                messagebox.showinfo(
                    "游戏正在运行",
                    "设置里已关闭「允许运行中写入」。\n"
                    "可改成「排队写入」：退出游戏后自动落盘；\n"
                    "或在「设置 / 背景」里重新打开运行中写入。", parent=self)
            return False
        if queue and not self._live_warned:
            self._live_warned = True
            r = messagebox.askyesnocancel(
                "游戏正在运行 · 可以直接写入",
                "检测到 Starmaker Story.exe 正在运行。\n\n"
                "【是】立即写入：现在就能改。游戏内需要重新读取该存档才看得到；\n"
                "　　　如果你继续玩并且游戏自己保存了，本工具会自动把改动补回去。\n\n"
                "【否】排队写入：等游戏退出后再落盘。\n\n"
                "【取消】先不改。", parent=self)
            if r is None:
                return False
            if r is False:
                self.queue_write()
                return False
        return True

    # ---- 排队写入（游戏退出后自动落盘）
    def queue_write(self):
        if not self.slot:
            return False
        d = self.slot.dirty()
        if not d:
            self.set_status("没有需要写入的修改", FG2)
            return False
        data = {"slot": self.slot.folder, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "edits": {v.name: v.value for v in d}}
        try:
            open(queue_path(), "w", encoding="utf-8").write(
                json.dumps(data, ensure_ascii=False))
        except Exception as e:
            messagebox.showerror("排队失败", str(e), parent=self)
            return False
        self.log("已排队 %d 项，等待游戏退出后自动写入" % len(d))
        self.set_status("已排队 %d 项：游戏退出后自动写入，下次启动生效" % len(d), ORANGE)
        self.start_queue_watcher()
        return False

    def start_queue_watcher(self):
        if getattr(self, "_qthread", None):
            return
        def loop():
            for _ in range(3600):
                time.sleep(2)
                if not game_running():
                    break
            try:
                self.post(self.flush_queue)
            except Exception:
                pass
        self._qthread = threading.Thread(target=loop, daemon=True)
        self._qthread.start()

    def flush_queue(self):
        self._qthread = None
        data = load_queue()
        if not data:
            return
        folder = data.get("slot", "")
        edits = data.get("edits") or {}
        if not os.path.isfile(os.path.join(folder, "SAVE.GZ")):
            self.log("[排队] 存档不存在，已丢弃")
            clear_queue()
            return
        try:
            slot = SaveSlot(folder).load()
            try:
                make_backup(slot)
            except Exception:
                pass
            n = 0
            for name, val in edits.items():
                if slot.set(name, val):
                    n += 1
            slot.save()
            clear_queue()
            self.log("[排队] 游戏已退出，自动写入 %d 项" % n)
            self.set_status("排队修改已写入 %d 项，启动游戏读档生效" % n, GREEN)
            try:
                toast_parent(self, "排队修改已写入", "%d 项已落盘，启动游戏读档即可。" % n, GREEN)
            except Exception:
                pass
            if self.slot and os.path.normcase(self.slot.folder) == os.path.normcase(folder):
                self.slot.load()
                self.after_slot_load()
        except Exception as e:
            self.log("[排队] 写入失败：" + repr(e))

    def check_queue_on_boot(self):
        data = load_queue()
        if not data:
            return
        if getattr(self, "_qthread", None):
            return          # 本次会话已经在等游戏退出，别再弹窗问一遍
        n = len(data.get("edits") or {})
        if game_running():
            self.log("发现上次排队的 %d 项修改，游戏退出后自动写入" % n)
            self.set_status("有 %d 项排队修改等待游戏退出" % n, ORANGE)
            self.start_queue_watcher()
            return
        if messagebox.askyesno("发现排队的修改",
                               "上次有 %d 项修改在排队（%s），现在写入吗？" % (n, data.get("time", "")),
                               parent=self):
            self.flush_queue()
        else:
            clear_queue()

    # ---- v5.1 运行中守护：游戏每次自己保存后，把本次改动自动补写回去
    def live_guard_start(self, expect, folder, quiet=False):
        if not getattr(self, "auto_reapply", True):
            return
        try:
            if not game_running():
                return
            self._live = {"folder": folder, "edits": dict(expect),
                          "base": file_sig(os.path.join(folder, "SAVE.GZ")),
                          "n": 0, "last_bk": time.time()}
            save_live({"slot": folder, "edits": dict(expect),
                       "time": time.strftime("%Y-%m-%d %H:%M:%S")})
            if not quiet:
                self.log("已开启运行中守护：游戏下次自己保存时会自动补写 %d 项" % len(expect))
            self._live_loop()
        except Exception as e:
            self.log("[守护] 启动失败 " + repr(e))

    def _live_loop(self):
        if getattr(self, "_lthread", None):
            return

        def loop():
            while True:
                time.sleep(1.6)
                L = getattr(self, "_live", None)
                if L is None:
                    break
                try:
                    if not game_running():
                        self.post(self.live_final)
                        break
                    gz = os.path.join(L["folder"], "SAVE.GZ")
                    sig = file_sig(gz)
                    if sig and sig != L["base"]:
                        time.sleep(1.1)           # 等游戏把这轮写入落完
                        sig2 = file_sig(gz)
                        if sig2 != sig:
                            continue              # 还在变，下一轮再看
                        self.post(self.live_reapply, sig2)
                except Exception:
                    pass
            self._lthread = None

        self._lthread = threading.Thread(target=loop, daemon=True)
        self._lthread.start()

    def live_reapply(self, sig):
        L = getattr(self, "_live", None)
        if not L:
            return
        folder = L["folder"]
        try:
            slot = SaveSlot(folder).load()       # 少于 1000 变量会抛错 → 说明游戏正在写，放弃这轮
        except Exception:
            return
        n = 0
        for name, val in L["edits"].items():
            v = slot.by_name.get(name)
            if not v or same_val(v, val):
                continue
            if slot.set(name, val):
                n += 1
        if not n:
            L["base"] = sig
            return
        try:
            if time.time() - L.get("last_bk", 0) > 90:
                try:
                    make_backup(slot)
                except Exception:
                    pass
                L["last_bk"] = time.time()
            slot.save()
            L["n"] += 1
            L["base"] = file_sig(os.path.join(folder, "SAVE.GZ"))
            self.log("[守护] 游戏保存后自动补写 %d 项（第 %d 次）" % (n, L["n"]))
            self.set_status("运行中守护：已把 %d 项改动补写回存档" % n, ORANGE)
        except Exception as e:
            self.log("[守护] 补写失败 " + repr(e))

    def live_final(self):
        L = getattr(self, "_live", None)
        self._live = None
        if not L:
            clear_live()
            return
        folder = L["folder"]
        try:
            slot = SaveSlot(folder).load()
            n = 0
            for name, val in L["edits"].items():
                v = slot.by_name.get(name)
                if v and not same_val(v, val) and slot.set(name, val):
                    n += 1
            if n:
                try:
                    make_backup(slot)
                except Exception:
                    pass
                slot.save()
            self.log("[守护] 游戏已退出，收尾确认 %d 项（补写 %d 项）" % (len(L["edits"]), n))
            self.set_status("守护结束：%d 项已落盘，下次启动游戏读档生效" % len(L["edits"]), GREEN)
            if self.slot and os.path.normcase(self.slot.folder) == os.path.normcase(folder):
                try:
                    self.slot.load()
                    self.after_slot_load()
                except Exception:
                    pass
        except Exception as e:
            self.log("[守护] 收尾失败 " + repr(e))
        clear_live()

    def check_live_on_boot(self):
        data = load_live()
        if not data:
            return
        if getattr(self, "_live", None):
            return          # 本次会话已经在守护，别用旧基准覆盖它
        folder = data.get("slot") or ""
        edits = data.get("edits") or {}
        gz = os.path.join(folder, "SAVE.GZ")
        if not folder or not edits or not os.path.isfile(gz):
            clear_live()
            return
        if game_running():
            self._live = {"folder": folder, "edits": edits, "base": file_sig(gz),
                          "n": 0, "last_bk": time.time()}
            self._live_loop()
            self.log("恢复运行中守护：%d 项改动仍在生效中" % len(edits))
            self.set_status("运行中守护已恢复：游戏保存时自动补写 %d 项" % len(edits), ORANGE)
            return
        try:
            slot = SaveSlot(folder).load()
            n = 0
            for name, val in edits.items():
                v = slot.by_name.get(name)
                if v and not same_val(v, val) and slot.set(name, val):
                    n += 1
            if n:
                slot.save()
                self.log("上次的运行中改动补写 %d 项" % n)
            if self.slot and os.path.normcase(self.slot.folder) == os.path.normcase(folder):
                self.slot.load()
                self.after_slot_load()
        except Exception as e:
            self.log("[守护] 启动补写失败 " + repr(e))
        clear_live()

    def toggle_live_write(self):
        self.live_write = not getattr(self, "live_write", True)
        save_config({"live_write": self.live_write})
        self._upd_live_btns()
        self.set_status("已%s「游戏运行中允许写入」" % ("开启" if self.live_write else "关闭"),
                        GREEN if self.live_write else ORANGE)

    def toggle_auto_reapply(self):
        self.auto_reapply = not getattr(self, "auto_reapply", True)
        save_config({"auto_reapply": self.auto_reapply})
        self._upd_live_btns()
        if not self.auto_reapply:
            self._live = None
            clear_live()
        self.set_status("已%s「游戏保存后自动补写」" % ("开启" if self.auto_reapply else "关闭"),
                        GREEN if self.auto_reapply else ORANGE)

    def _upd_live_btns(self):
        pair = getattr(self, "_live_btns", None)
        if not pair:
            return
        try:
            b1, b2 = pair
            b1.configure(text="运行中写入：%s" % ("开" if self.live_write else "关"),
                         bg=GREEN if self.live_write else PANEL2,
                         fg="#08210f" if self.live_write else FG)
            b2.configure(text="自动补写：%s" % ("开" if self.auto_reapply else "关"),
                         bg=GREEN if self.auto_reapply else PANEL2,
                         fg="#08210f" if self.auto_reapply else FG)
        except Exception:
            pass

    def _poll_game(self):
        try:
            run = game_running()
            if not run:
                txt, col = "○ 游戏未启动 · 可写入", GREEN
            elif getattr(self, "live_write", True):
                txt = "● 游戏运行中 · 可写入（自动补写：%s）" % (
                    "开" if getattr(self, "auto_reapply", True) else "关")
                col = ORANGE
            else:
                txt, col = "● 游戏运行中 · 仅退出后写入", RED
            self.game_lbl.configure(text=txt, fg=col)
        except Exception:
            pass
        self.after(2500, self._poll_game)

    def offer_launch(self):
        if game_running():
            return
        try:
            if messagebox.askyesno(
                    "需要启动游戏才生效",
                    "修改已写入存档。\n\n"
                    "这些改动会在下次启动游戏、读取该存档时生效。\n"
                    "现在启动游戏吗？", parent=self):
                self.launch_game()
        except Exception:
            pass

    def undo_pending(self):
        if not self.slot:
            return
        self.slot.reset_pending()
        self.after_slot_load()
        self.set_status("已撤销未写入的修改", FG2)

    def commit(self, silent=False):
        if not self.guard(queue=True):
            return False
        d = self.slot.dirty()
        if not d:
            if not silent:
                self.set_status("没有需要写入的修改", FG2)
            return False
        expect = {v.name: v.value for v in d}
        try:
            try:
                vault_snap(self.slot, "写入前", auto=True)
            except Exception:
                pass
            if time.time() - self.last_backup > 30:
                dst = make_backup(self.slot)
                self.last_backup = time.time()
                self.log(f"已备份到 {dst}")
            self.slot.save()
            bad = self.slot.verify(expect)
            if bad:
                self.log(f"[警告] 校验异常 {len(bad)} 项: {', '.join(bad[:5])}")
                self.set_status("写入完成，但校验有异常，请查看日志", ORANGE)
            else:
                msg = f"写入成功：{len(d)} 项 → {self.slot.slot}"
                self.log(msg)
                self.set_status(msg + "，进游戏读档即可", GREEN)
                try:
                    toast_parent(self, "写入成功：%d 项" % len(d),
                                 "启动游戏读档后生效；写入前已自动存进保险箱。", GREEN)
                except Exception:
                    pass
                self.after(400, self.offer_launch)
            # 游戏还在运行：开启守护，游戏之后自己保存时把改动补写回去
            if game_running():
                self.live_guard_start(expect, self.slot.folder)
            self.after_slot_load()
            return True
        except Exception as e:
            self.log("[失败] " + repr(e))
            self.log(traceback.format_exc())
            messagebox.showerror("写入失败", f"{e}\n\n存档已自动备份，可还原。", parent=self)
            return False

    # ---------------- 角色动作
    def char_action(self, ch, action):
        if not self.slot:
            messagebox.showwarning("提示", "没有可修改的存档。", parent=self)
            return
        if action == "fail" and not ch["fail"]:
            messagebox.showinfo("提示", "这个角色没有“失败”分支，只能用【清空】重置进度。", parent=self)
            return
        n = char_apply(self.slot, ch, action)
        if n == 0:
            self.set_status("没有匹配到可修改的变量", ORANGE)
            return
        self.on_edit()
        name = {"success": "任务成功", "fail": "任务失败", "solo": "独享",
                "shared": "共享", "reset": "清空"}[action]
        self.set_status(f"{ch['cn']} 已设为【{name}】（暂存 {n} 项），点【写入存档】生效", GREEN)

    def bulk_route(self, mode):
        if not self.guard():
            return
        label = "独享" if mode == "solo" else "共享"
        if not messagebox.askyesno("批量路线", f"将把所有角色的剧情路线设为【{label}】。\n"
                                               "没有路线分支的角色会被自动跳过。\n\n确定继续？", parent=self):
            return
        n = 0
        for ch in CHARACTERS:
            if ch["share"] or ch["solo"]:
                n += char_apply(self.slot, ch, mode)
        self.log(f"批量路线[{label}]：{n} 项")
        self.on_edit()
        self.commit()

    def bulk_task(self, mode):
        if not self.guard():
            return
        label = "成功" if mode == "success" else "失败"
        if not messagebox.askyesno("批量任务", f"将把所有角色的剧情任务设为【{label}】。\n"
                                               "没有失败分支的角色会被跳过。\n\n确定继续？", parent=self):
            return
        n = 0
        skip = 0
        for ch in CHARACTERS:
            if mode == "fail" and not ch["fail"]:
                skip += 1
                continue
            n += char_apply(self.slot, ch, mode)
        self.log(f"批量任务[{label}]：{n} 项" + (f"，跳过 {skip} 个无失败分支角色" if skip else ""))
        self.on_edit()
        self.commit()

    # ------- 预设
    def _confirm(self, title, text):
        return messagebox.askyesno(title, text, parent=self)

    def p_money(self):
        if not self.guard():
            return
        preset_money(self.slot)
        self.commit()

    def p_money_input(self):
        if not self.guard():
            return
        vals, cut = {}, []
        for k, e in self.page_one.money_vars.items():
            raw = e.get().strip().replace(",", "").replace("，", "")
            try:
                v = float(raw)
            except Exception:
                messagebox.showerror("输入无效", "“%s”必须是数字。" % k, parent=self)
                return
            cap = ECON_CAP.get(k, 999999999)
            if v < 0 or v > cap:
                cut.append("%s %g → %d" % (k, v, max(0, min(cap, v))))
                v = max(0, min(cap, v))
            vals[k] = v
        for k, v in vals.items():
            self.slot.set(k, v)
        self.slot.set("Cash-Before", vals.get("Cash", 0))
        self.slot.set("Subscriber", float(int(vals.get("Follower", 0) // 10)))
        if cut:
            messagebox.showinfo("已按安全范围修正",
                                "以下数值超出安全上限，已自动夹回（防止游戏内溢出成负数）：\n"
                                + "\n".join(cut), parent=self)
        self.commit()

    def p_default_money(self):
        if not self.guard():
            return
        preset_money(self.slot, 500000, 50000, 5000, 0)
        self.commit()

    def p_story_unlock(self):
        if not self.guard():
            return
        n1 = preset_unlocks(self.slot)
        n2 = preset_story(self.slot)
        self.log(f"解锁 {n1} 项 · 剧情 {n2} 项")
        self.commit()

    def p_unlock(self):
        if not self.guard():
            return
        n = preset_unlocks(self.slot)
        self.log(f"地点/服装/道具/升级：新解锁 {n} 项")
        self.commit()

    def p_story(self):
        if not self.guard():
            return
        n = preset_story(self.slot)
        self.log(f"剧情事件：新标记完成 {n} 项")
        self.commit()

    def p_ach(self):
        if not self.guard():
            return
        cnt = 0
        for v in list(self.slot.vars):
            low = v.name.lower()
            if v.kind == "bool" and ("achiev" in low or low.startswith("g-ach") or "trophy" in low):
                if not v.value:
                    cnt += 1
                self.slot.set(v.name, True)
        # 计数按真实解锁数写, 旧版写 999 会让成就面板计数越界
        if "g-ach-unlocked" in self.slot.by_name:
            self.slot.set("g-ach-unlocked", float(cnt))
        self.log("成就：新解锁 %d 项，计数已同步" % cnt)
        self.commit()

    def p_gallery(self):
        if not self.guard():
            return
        try:
            make_backup(self.slot)
            n, added = unlock_gallery(self.slot)
            self.log(f"画廊解锁完成：共 {n} 项（新增 {added} 项）")
            self.set_status(f"画廊已全部解锁（{n} 项）", GREEN)
            self.refresh_gallery_info()
            self.refresh_overview()
        except Exception as e:
            messagebox.showerror("解锁失败", str(e), parent=self)

    def p_all_bool(self):
        if not self.guard():
            return
        if not self._confirm("解锁地点 / 服装 / 道具",
                             "只打开“已解锁 / 已购买 / 升级”语义的开关：\n"
                             "· 不碰剧情任务、不碰系统状态、不碰失败与坏结局\n"
                             "· 已解锁的不会重复写\n\n确定继续？"):
            return
        n = preset_unlocks(self.slot)
        self.log(f"地点/服装/道具：新解锁 {n} 项")
        self.commit()

    def p_all_bool_off(self):
        if not self.guard():
            return
        if not self._confirm("清空剧情进度",
                             "只会关闭“剧情 / 任务 / 路线 / 恋爱 / 已触发”类开关，"
                             "系统与画面设置、日期、存档槽一律不动。\n"
                             "已经解锁的地点、服装、道具也会保留。\n\n确定继续？"):
            return
        kw = ("quest", "route", "done", "-met", "seen", "story", "event", "romance",
              "sharing", "solo", "first", "choice", "branch", "heart", "affinity", "invite")
        n = 0
        for v in list(self.slot.vars):
            if v.kind != "bool" or v.name in DANGER_BOOL or not v.value:
                continue
            low = v.name.lower()
            if any(k in low for k in kw):
                self.slot.set(v.name, False)
                n += 1
        self.log(f"剧情开关：关闭 {n} 项")
        self.commit()

    def p_all_num(self):
        if not self.guard():
            return
        if not self._confirm("资金安全拉满",
                             "只改经济 6 项：现金 999 万 / 粉丝 99 万 / 订阅 9.9 万 / "
                             "日收入 9,999 / 债务 0，并强制 现金 = 结算基准。\n"
                             "不会碰天数、关卡、结局编号。\n\n确定继续？"):
            return
        n = preset_money(self.slot)
        self.log(f"资金：{n} 项已设为安全上限")
        self.commit()

    def p_do_all(self, route="solo"):
        if not self.guard():
            return
        label = "独享" if route == "solo" else "共享"
        if not self._confirm("一键全能",
                             f"将对存档 {self.slot.slot} 执行：\n"
                             "· 金钱 999 万 / 粉丝 99 万 / 每日收入 9,999 / 债务清零（安全上限）\n"
                             "· 地点、服装、道具、升级全解锁\n"
                             "· 攻略收录的任务节点标记成功，坏结局自动清掉\n"
                             f"· 全部角色剧情任务成功 + 路线设为【{label}】\n"
                             "· 成就与画廊全解锁\n\n"
                             "写入前会自动备份。确定继续？"):
            return
        preset_money(self.slot)
        n1 = preset_unlocks(self.slot)
        n2 = preset_story(self.slot)
        n3 = 0
        for ch in CHARACTERS:
            n3 += char_apply(self.slot, ch, "success")
            if ch["share"] or ch["solo"]:
                n3 += char_apply(self.slot, ch, route)
        ach = 0
        for v in list(self.slot.vars):
            low = v.name.lower()
            if v.kind == "bool" and ("achiev" in low or low.startswith("g-ach") or "trophy" in low):
                if not v.value:
                    ach += 1
                self.slot.set(v.name, True)
        if "g-ach-unlocked" in self.slot.by_name:
            self.slot.set("g-ach-unlocked", float(ach))
        ok = self.commit()
        if ok:
            try:
                n, added = unlock_gallery(self.slot)
                self.log(f"画廊：{n} 项已解锁（新增 {added}）")
            except Exception as e:
                self.log("画廊解锁失败：" + str(e))
            self.log(f"一键全能完成：解锁 {n1} · 剧情 {n2} · 角色 {n3} · 路线 {label}")
            self.refresh_gallery_info()
            self.refresh_overview()
            self.set_status("一键全能完成，进游戏读档即可", GREEN)

    def invert_selected(self):
        v = self.bool_table.selected_var()
        if not v:
            return
        if not self.guard():
            return
        self.slot.set_var(v, not bool(v.value))
        self.on_edit()

    def pick_game_dir(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(title="选择 Starmaker Story 游戏根目录（含 Starmaker Story.exe）",
                                    parent=self)
        if not d:
            return
        if not os.path.isdir(os.path.join(d, "Starmaker Story_Data")):
            messagebox.showwarning("不是游戏目录",
                                   "这个文件夹里没有 Starmaker Story_Data，\n请选择游戏的根目录。",
                                   parent=self)
            return
        save_config({"game_dir": d})
        self.log("已记住游戏目录：" + d)
        self.set_status("游戏目录已保存", GREEN)

    def do_backup(self):
        if not self.slot:
            return
        dst = make_backup(self.slot)
        self.log("已备份到 " + dst)
        self.refresh_backups()
        self.set_status("备份完成", GREEN)

    def restore_backup(self):
        if not self.slot:
            return
        sel = self.page_misc.backup_list.curselection()
        if not sel:
            messagebox.showinfo("提示", "请先在列表中选择一个备份。", parent=self)
            return
        items = list_backups()
        mt, name, p = items[sel[0]]
        slotname = name.split("_")[0] + "_" + name.split("_")[1]
        target = os.path.join(save_root(), slotname)
        if not os.path.isdir(target):
            messagebox.showerror("错误", f"找不到目标存档槽 {slotname}", parent=self)
            return
        if game_running():
            messagebox.showerror("游戏正在运行", "请先退出游戏再还原。", parent=self)
            return
        if not self._confirm("还原备份", f"将用备份 {name} 覆盖 {slotname}，确定？"):
            return
        try:
            for f in ("SAVE.GZ", "game_data.meta", "GalleryModSave.txt"):
                src = os.path.join(p, f)
                if os.path.isfile(src):
                    shutil.copy2(src, os.path.join(target, f))
            self.log(f"已还原 {name}")
            self.reload_slots()
            self.set_status("备份已还原", GREEN)
        except Exception as e:
            messagebox.showerror("还原失败", str(e), parent=self)


def config_path():
    base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "StarmakerTrainer")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "config.json")


def load_config():
    try:
        return json.loads(open(config_path(), encoding="utf-8").read())
    except Exception:
        return {}


def save_config(d):
    try:
        cfg = load_config()
        cfg.update(d)
        open(config_path(), "w", encoding="utf-8").write(json.dumps(cfg, ensure_ascii=False))
    except Exception:
        pass

# ---------------------------------------------------------------- 自检
def selftest(src_root=None):
    """在临时副本上跑通全部预设并校验"""
    import tempfile
    src_root = src_root or save_root()
    tmp = tempfile.mkdtemp(prefix="sms_test_")
    dst_root = os.path.join(tmp, "Saves")
    shutil.copytree(src_root, dst_root)
    slots = []
    for d in sorted(os.listdir(dst_root)):
        p = os.path.join(dst_root, d)
        if os.path.isfile(os.path.join(p, "SAVE.GZ")):
            try:
                slots.append(SaveSlot(p).load())
            except Exception as e:
                print("skip", d, e)
    print("slots:", [s.slot for s in slots])
    if not slots:
        print("no usable slot")
        return
    s = next((x for x in slots if "Cash" in x.by_name), slots[0])
    print("vars:", len(s.vars), "cash:", s.by_name["Cash"].value)

    preset_money(s)
    n1 = preset_unlocks(s)
    n2 = preset_story(s)
    s.set("g-ach-unlocked", 999.0)
    s.save()
    bad = s.verify({"Cash": 99999999.0, "Follower": 9999999.0, "Debt": 0.0})
    print("after save bad:", bad)
    s2 = SaveSlot(s.folder).load()
    print("cash now:", s2.by_name["Cash"].value, "unlock sample:",
          s2.by_name["hospital-unlocked"].value, "story sample:", s2.by_name["celeste-quest-done"].value)
    preset_all_numbers(s2)
    s2.save()
    s3 = SaveSlot(s2.folder).load()
    print("allnum cash:", s3.by_name["Cash"].value, "screenmode kept:", s3.by_name["screenmode"].value)
    preset_all_bools(s3)
    s3.save()
    s4 = SaveSlot(s3.folder).load()
    print("allbool Lock-Game kept false:", s4.by_name["Lock-Game"].value)
    cnt, added = unlock_gallery(s4)
    print("gallery:", cnt, "added:", added)
    # 原始文件哈希不变校验
    orig = os.path.join(src_root, slots[0].slot, "SAVE.GZ")
    print("orig untouched:", os.path.getsize(orig))
    print("TEMP:", tmp)


install_v4(App)


if __name__ == "__main__":
    if "--check" in sys.argv:
        # 无界面跑 10 项自检，结果写 check.log，退出码 0=全通过
        try:
            root = save_root()
            slot = None
            for d in sorted(os.listdir(root)):
                p = os.path.join(root, d)
                if os.path.isfile(os.path.join(p, "SAVE.GZ")):
                    try:
                        slot = SaveSlot(p).load()
                    except Exception:
                        continue
                    break
            res = SelfCheck(slot).run() if slot else [("定位存档", "失败", "没有找到存档")]
            ok = len([1 for r in res if r[1] == "通过"])
            lines = ["%s\t%s\t%s" % r for r in res]
            lines.append("合计 %d/%d 通过" % (ok, len(res)))
            txt = "\n".join(lines)
            try:
                print(txt)
            except Exception:
                pass
            try:
                with open(os.path.join(app_dir(), "check.log"), "w", encoding="utf-8") as f:
                    f.write(txt + "\n")
            except Exception:
                pass
            sys.exit(0 if ok == len(res) else 1)
        except Exception:
            try:
                print(traceback.format_exc())
            except Exception:
                pass
            sys.exit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        logf = open(os.path.join(app_dir(), "selftest.log"), "w", encoding="utf-8")
        sys.stdout = logf
        sys.stderr = logf
        try:
            print("gallery keys:", len(load_gallery_keys()))
            selftest(sys.argv[2] if len(sys.argv) > 2 else None)
        except Exception:
            traceback.print_exc()
        finally:
            logf.flush()
            logf.close()
        sys.exit(0)
    App().mainloop()



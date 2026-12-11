// Starmaker 实时修改器（BepInEx 插件）v1.1
// 直接改游戏内存里的 GameCreator 全局变量 → 立刻生效，不用重启、不用读档。
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using BepInEx;
using BepInEx.Configuration;
using GameCreator.Runtime.Variables;
using UnityEngine;

namespace StarmakerLive
{
    [BepInPlugin("starmaker.live.trainer", "Starmaker Live Trainer", "1.5.0")]
    public class LiveTrainer : BaseUnityPlugin
    {
        class Entry
        {
            public GlobalNameVariables Asset;
            public string Group;
            public string Name;
            public string Decl;          // 变量声明类型（bool / number / string …），来自 NameList.TypeIds
            public string Key { get { return Group + "/" + Name; } }
        }

        static readonly string[] DangerBool =
        {
            "lock-game", "failsave", "after-talk", "talk-button", "start-transfer",
            "screenmode", "selected-car", "total-playtime"
        };
        static readonly string[] DangerNum =
        {
            "day", "dayspassed", "active-level", "active-ending", "cash-before",
            "screenmode", "total-playtime"
        };
        static readonly string[] BadPat =
        {
            "fail", "dead", "kidnap", "prison", "hate", "declin", "betray",
            "trapped", "badend", "bad-end", "gameover", "game-over", "ruin",
            "-left", "left-", "walk-out", "walkout", "abandon"
        };
        static readonly string[] UnlockPat =
        {
            "unlock", "-seen", "bought", "owned", "purchase", "outfit", "costume",
            "clothes", "wardrobe", "location", "map-", "shop", "item", "inventory",
            "upgrade", "gallery", "scene", "photo", "achievement", "recipe", "skill"
        };

        readonly List<Entry> all = new List<Entry>();
        readonly List<string> groups = new List<string>();
        readonly Dictionary<string, GlobalNameVariables> assetMap = new Dictionary<string, GlobalNameVariables>();
        GlobalNameVariablesManager mgr;
        bool ready;
        bool selfTested;
        bool autoShown;
        bool dumped;
        bool guiLogged;
        bool showHelp;
        bool inBatch;
        string lastBadKey;
        float scanT;
        string scanMsg = "正在连接游戏变量…";

        bool show;
        Rect win = new Rect(0, 0, 940, 660);
        float winW = 940f, winH = 660f, paraW = 880f, uiK = 1f, lw = 1920f, lh = 1080f;
        bool placed;
        int tab;
        string search = "";
        string charSearch = "";
        string groupFilter = "";
        Vector2 scrollV, scrollC;
        string editText = "";
        string status = "";
        float statusT;

        List<KeyValuePair<Entry, object>> snap;
        string snapLabel = "";

        Font uiFont;
        Texture2D tBg, tBtn, tBtnH, tBtnA, tPri, tPriH, tBox, tRow, tRowOn;
        GUIStyle sWin, sTitle, sSub, sLbl, sSmall, sPara, sBtn, sPriBtn, sTabOn, sTabOff, sBox, sRow, sRowHi, sPh, sPh2;

        ConfigEntry<string> hotToggle, hotAll, hotMoney, hotUnlock;
        ConfigEntry<bool> autoShow;
        ConfigEntry<bool> selfTestOn;
        ConfigEntry<bool> shieldOn;
        ConfigEntry<int> startTab;

        // 防点击穿透：面板打开时关掉游戏的 EventSystem，避免点按钮同时点到游戏里
        object evtSystem;
        bool shielded;
        float shieldT;

        // 变量列表缓存（避免每帧重建 1926 项 + 重复模糊匹配）
        List<Entry> cacheList;
        string cacheSearch;
        string cacheGroup;
        int cacheCount = -1;

        // 名称索引 + 显示缓存：角色页每帧要读几百次变量，直接调 mgr.Get 会卡
        readonly Dictionary<string, List<Entry>> nameMap = new Dictionary<string, List<Entry>>(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, object> valCache = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, string> hintCache = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        float valCacheT;

        int framesShown;
        int varPage;
        int groupPage;
        int expandedChar = -1;
        Entry selEntry;

        // 角色立绘（从攻略 PDF 提取，打包进 DLL，不额外放文件）
        readonly Dictionary<string, string> portraitB64 = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, Texture2D> portraitTex = new Dictionary<string, Texture2D>(StringComparer.OrdinalIgnoreCase);
        bool portraitsLoaded;

        // ---------------- 生命周期
        void Awake()
        {
            hotToggle = Config.Bind("热键", "开关面板", "F8", "打开/关闭实时修改面板");
            hotAll = Config.Bind("热键", "一键全能", "F7", "资金+解锁+剧情全成功+路线统一");
            hotMoney = Config.Bind("热键", "资金拉满", "F9", "只改经济六项（安全上限）");
            hotUnlock = Config.Bind("热键", "全部解锁", "F10", "解锁地点/服装/道具/画廊等");
            autoShow = Config.Bind("界面", "进入游戏自动打开面板", true, "开启后连上变量就自动显示面板，不用按热键");
            selfTestOn = Config.Bind("界面", "启动自检", false, "开启后每次启动会写一次测试金额再还原，并在日志里打印结果，用于排查写入是否正常");
            shieldOn = Config.Bind("界面", "打开面板时屏蔽游戏点击", true, "防止点修改器按钮时同时点到游戏里（关掉就是原样穿透）");
            startTab = Config.Bind("界面", "启动页", 0, "打开面板时停在哪一页：0=预设 1=变量 2=角色任务 3=关于");
            try
            {
                uiFont = Font.CreateDynamicFontFromOSFont(
                    new string[] { "Microsoft YaHei", "SimHei", "Arial Unicode MS", "Arial" }, 15);
            }
            catch { uiFont = null; }
            tab = Mathf.Clamp(startTab.Value, 0, 3); expandedChar = -1; scrollV = Vector2.zero; scrollC = Vector2.zero;
            Log("插件已加载，等待游戏初始化…默认页=预设");
        }

        void Update()
        {
            try
            {
                if (!ready)
                {
                    scanT -= Time.unscaledDeltaTime;
                    if (scanT <= 0f) { scanT = 1.5f; TryScan(); }
                }
                if (KeyDown(hotToggle.Value)) show = !show;
                if (KeyDown(hotAll.Value)) { EnsureReady(); if (ready) PresetAll(); }
                if (KeyDown(hotMoney.Value)) { EnsureReady(); if (ready) PresetMoney(); }
                if (KeyDown(hotUnlock.Value)) { EnsureReady(); if (ready) PresetUnlock(); }
                ApplyShield();
                if (statusT > 0f) statusT -= Time.unscaledDeltaTime;
            }
            catch (Exception e) { Log("Update EX " + e); }
        }

        bool KeyDown(string key)
        {
            if (string.IsNullOrEmpty(key)) return false;
            key = key.Trim();
            try { return Input.GetKeyDown((KeyCode)Enum.Parse(typeof(KeyCode), key, true)); }
            catch
            {
                if (lastBadKey != key) { lastBadKey = key; Log("热键无效：" + key + "（cfg 里要写成 F8 这种 KeyCode 名称）"); }
                return false;
            }
        }

        // 面板打开时把游戏的 EventSystem 停掉，点修改器按钮就不会顺带点到游戏里。
        // 只关“当前场景正在用的那个”，并且只还原自己关掉的那一个：
        // 以前缓存了第一次找到的 EventSystem，换场景后会关错对象，或者把本来就关着的一直关着。
        void ApplyShield()
        {
            bool want = show && shieldOn != null && shieldOn.Value;
            if (want == shielded) return;
            if (Time.unscaledTime < shieldT) return;
            shieldT = Time.unscaledTime + 0.3f;
            try
            {
                if (want)
                {
                    object cur = CurrentEventSystem();
                    if (cur == null || (cur as UnityEngine.Object) == null) return;   // 还没建好，下一轮再试
                    var en = cur.GetType().GetProperty("enabled");
                    if (en == null) return;
                    if ((bool)en.GetValue(cur, null))
                    {
                        en.SetValue(cur, false, null);
                        evtSystem = cur;
                    }
                    shielded = true;
                }
                else
                {
                    if (evtSystem != null && (evtSystem as UnityEngine.Object) != null)
                    {
                        var en = evtSystem.GetType().GetProperty("enabled");
                        if (en != null) en.SetValue(evtSystem, true, null);
                    }
                    evtSystem = null;
                    shielded = false;
                }
            }
            catch (Exception e) { shielded = want; Log("屏蔽游戏点击失败：" + e.Message); }
        }

        object CurrentEventSystem()
        {
            var t = Type.GetType("UnityEngine.EventSystems.EventSystem, UnityEngine.UI");
            if (t == null) return null;
            var cur = t.GetProperty("current", BindingFlags.Public | BindingFlags.Static);
            return cur == null ? null : cur.GetValue(null);
        }

        void OnDestroy()
        {
            show = false;
            try { ApplyShield(); } catch { }
        }

        // ---------------- 连接
        void TryScan()
        {
            try
            {
                mgr = GlobalNameVariablesManager.Instance;
                if (mgr == null) { scanMsg = "等待 GameCreator 初始化…"; return; }
                var found = Resources.FindObjectsOfTypeAll<GlobalNameVariables>();
                if (found == null || found.Length == 0) { scanMsg = "未找到变量组，继续等待…"; return; }
                int before = all.Count;
                all.Clear(); groups.Clear(); assetMap.Clear(); nameMap.Clear();
                var seen = new HashSet<string>();
                for (int i = 0; i < found.Length; i++)
                {
                    var a = found[i];
                    if (a == null) continue;
                    string[] ns = null;
                    try { ns = a.Names; } catch { continue; }
                    if (ns == null || ns.Length == 0) continue;
                    if (seen.Contains(a.name)) continue;
                    seen.Add(a.name);
                    groups.Add(a.name);
                    assetMap[a.name] = a;
                    string[] decls = DeclTypes(a, ns);
                    for (int k = 0; k < ns.Length; k++)
                    {
                        if (string.IsNullOrEmpty(ns[k])) continue;
                        var e = new Entry();
                        e.Asset = a; e.Group = a.name; e.Name = ns[k];
                        e.Decl = decls != null && k < decls.Length ? decls[k] : "";
                        all.Add(e);
                        List<Entry> lst;
                        if (!nameMap.TryGetValue(e.Name, out lst)) { lst = new List<Entry>(); nameMap[e.Name] = lst; }
                        lst.Add(e);
                    }
                }
                valCache.Clear();
                groups.Sort();
                cacheCount = -1;
                ready = all.Count > 50;
                scanMsg = ready ? ("● 已连接 " + groups.Count + " 组 / " + all.Count + " 项") : "变量太少，继续等待…";
                if (ready && before != all.Count) Log("扫描完成：" + scanMsg);
                if (ready && !selfTested) { selfTested = true; if (selfTestOn != null && selfTestOn.Value) SelfTest(); }
                if (ready && !dumped) { dumped = true; DumpVars(); CheckCharData(); }
                if (ready && autoShow != null && autoShow.Value && !autoShown) { autoShown = true; show = true; Log("面板已自动打开"); }
            }
            catch (Exception e) { scanMsg = "扫描异常：" + e.GetType().Name; Log("scan ex " + e); }
        }

        // 角色数据自检：攻略里写的分支名有可能和游戏内变量名对不上（点了写不进去）。
        // 启动时核对一遍并写日志，面板里也会把这种条目灰显。
        void CheckCharData()
        {
            int total = 0, miss = 0;
            var samples = new List<string>();
            for (int c = 0; c < Data.Chars.Length; c++)
            {
                var ch = Data.Chars[c];
                for (int pass = 0; pass < 4; pass++)
                {
                    string[] arr = pass == 0 ? ch.Done : pass == 1 ? ch.Fail : pass == 2 ? ch.Solo : ch.Share;
                    if (arr == null) continue;
                    for (int i = 0; i < arr.Length; i++)
                    {
                        total++;
                        if (EntriesOf(arr[i]).Count == 0)
                        {
                            miss++;
                            if (samples.Count < 8) samples.Add(ch.Cn + ":" + arr[i]);
                        }
                    }
                }
            }
            Log("角色分支核对：有效 " + (total - miss) + " / " + total + " 条" +
                (miss > 0 ? "，另有 " + miss + " 条游戏里没有对应标记（" + string.Join("、", samples.ToArray()) + "…）" : "，全部对得上"));
        }
        // 启动自检：读一次 Cash，写入测试值，再读回，最后恢复原值；全过程写日志
        void SelfTest()
        {
            try
            {
                Entry cash = null;
                Entry cb = null;
                for (int i = 0; i < all.Count; i++)
                {
                    var e = all[i];
                    if (e.Name == "Cash" && e.Group == "Core") cash = e;
                    if (e.Name == "Cash-Before" && e.Group == "Core") cb = e;
                }
                if (cash == null) { Log("自检：没找到 Core/Cash"); return; }
                object old = Get(cash);
                object oldCb = cb == null ? null : Get(cb);
                Log("自检：Cash 原值 = " + (old == null ? "null" : old.ToString()) + "，Cash-Before 原值 = " + (oldCb == null ? "null" : oldCb.ToString()));
                bool ok = Set(cash, "1234567");
                object after = Get(cash);
                Log("自检：写入 1234567 返回=" + ok + "，读回=" + (after == null ? "null" : after.ToString()));
                if (cb != null)
                {
                    bool ok2 = Set(cb, "1234567");
                    Log("自检：Cash-Before 写回=" + ok2);
                }
                double restore = 0, restoreCb = 0;
                try { restore = Convert.ToDouble(old); } catch { }
                try { if (oldCb != null) restoreCb = Convert.ToDouble(oldCb); else restoreCb = restore; } catch { restoreCb = restore; }
                Set(cash, restore);
                if (cb != null) Set(cb, restoreCb);
                Log("自检：已还原 Cash = " + restore.ToString("0") + "（读回 " + Get(cash) + "）、Cash-Before = " + restoreCb.ToString("0"));

                // 第二段：数字型开关（路线类）必须能用「开/关」写法写进去，并原样还原
                var rl = EntriesOf("bafa-kirbyloveroute");
                if (rl.Count > 0)
                {
                    var re = rl[0];
                    object r0 = Get(re);
                    Log("自检：路线变量 " + re.Key + " 声明类型=" + re.Decl + " 原值=" + (r0 == null ? "null" : r0.ToString()));
                    bool w1 = Set(re, true);
                    Log("自检：写「开」返回=" + w1 + "，读回=" + Get(re));
                    Set(re, false);
                    Log("自检：写「关」读回=" + Get(re));
                    if (r0 != null) Set(re, r0);
                    Log("自检：已还原路线变量=" + Get(re));
                }
                else Log("自检：没找到 bafa-kirbyloveroute");

                // 第三段：只打印空值变量的声明类型（空值无法还原成“空”，所以不写，避免留下副作用）
                int shownNull = 0;
                for (int i = 0; i < all.Count && shownNull < 3; i++)
                {
                    if (Get(all[i]) != null) continue;
                    shownNull++;
                    Log("自检：空值变量 " + all[i].Key + " 声明类型=" + all[i].Decl);
                }

                // 第四段：整套「剧情全成功 + 全独享」跑一遍再整体撤销，确认批量写入没有被拒的项
                Log("自检：开始整体剧情测试（跑完自动撤销）");
                PresetStory("solo");
                UndoSnap();
                Log("自检：整体剧情测试结束（上面若有「不是有效数值 / 写入未生效」就是还有问题）");
            }
            catch (Exception e) { Log("自检异常 " + e); }
        }

        // 读取 NameList.TypeIds，拿到每个变量的“声明类型”。值本身可能是 null（没赋过值），
        // 这时只能靠声明类型判断该写 bool 还是数字，否则会写成 0 或直接失败。
        string[] DeclTypes(GlobalNameVariables a, string[] names)
        {
            try
            {
                var np = a.GetType().GetProperty("NameList", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (np == null) { DeclLog("没有 NameList 属性"); return null; }
                object nl = np.GetValue(a, null);
                if (nl == null) { DeclLog("NameList 为空"); return null; }
                var tp = nl.GetType().GetProperty("TypeIds", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (tp == null) { DeclLog("NameList 没有 TypeIds 属性"); return null; }
                var arr = tp.GetValue(nl, null) as Array;
                if (arr == null) { DeclLog("TypeIds 不是数组"); return null; }
                string[] res = new string[names.Length];
                int n = Math.Min(names.Length, arr.Length);
                for (int i = 0; i < n; i++) res[i] = IdText(arr.GetValue(i));
                DeclLog("TypeIds 长度=" + arr.Length + " Names=" + names.Length + " 第一项=" + (arr.Length > 0 ? IdText(arr.GetValue(0)) : "-"));
                return res;
            }
            catch (Exception e) { DeclLog("EX " + e.GetType().Name + " " + e.Message); return null; }
        }

        bool declLogged;
        void DeclLog(string s)
        {
            if (declLogged) return;
            declLogged = true;
            Log("声明类型读取：" + s);
        }

        string IdText(object id)
        {
            if (id == null) return "";
            try
            {
                var t = id.GetType();
                var p = t.GetProperty("String", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (p == null) p = t.GetProperty("Value");
                if (p == null) p = t.GetProperty("Hash");
                if (p != null)
                {
                    object v = p.GetValue(id, null);
                    if (v != null) return v.ToString();
                }
            }
            catch { }
            try { return id.ToString(); } catch { return ""; }
        }

        // 把当前所有变量的「组/名/类型/值」导出成 TSV，用于确认每项真实类型（尤其路线类变量）
        void DumpVars()
        {
            try
            {
                var sb = new StringBuilder();
                sb.AppendLine("group\tname\tdecl\ttype\tvalue");
                for (int i = 0; i < all.Count; i++)
                {
                    var e = all[i];
                    object v = Get(e);
                    string ty = v == null ? "null" : v.GetType().Name;
                    string val = v == null ? "" : v.ToString();
                    sb.Append(e.Group).Append('\t').Append(e.Name).Append('\t').Append(e.Decl).Append('\t').Append(ty).Append('\t')
                      .Append(val.Replace("\t", " ").Replace("\r", " ").Replace("\n", " ")).Append("\r\n");
                }
                File.WriteAllText(Path.Combine(Paths.GameRootPath, "vars_dump.tsv"), sb.ToString(), Encoding.UTF8);
                Log("变量清单已导出：vars_dump.tsv（" + all.Count + " 项）");
            }
            catch (Exception e) { Log("导出失败 " + e.Message); }
        }

        void EnsureReady()
        {
            if (!ready) TryScan();
            if (!ready) Toast("还没连上游戏变量，请先进入存档");
        }

        // ---------------- 读写
        object Get(Entry e)
        {
            try
            {
                var a = AssetOf(e.Group);
                if (a == null) return null;
                return mgr.Get(a, e.Name);
            }
            catch { return null; }
        }

        // 按组名取资产；缓存失效（读档/新游戏后实例被换掉）时会重新找一次
        GlobalNameVariables AssetOf(string group)
        {
            GlobalNameVariables a;
            if (assetMap.TryGetValue(group, out a) && a != null) return a;
            assetMap.Remove(group);
            var found = Resources.FindObjectsOfTypeAll<GlobalNameVariables>();
            if (found != null)
                for (int i = 0; i < found.Length; i++)
                {
                    if (found[i] == null) continue;
                    if (!assetMap.ContainsKey(found[i].name)) assetMap[found[i].name] = found[i];
                    if (found[i].name == group) return found[i];
                }
            return null;
        }

        bool Set(Entry e, object v)
        {
            if (e == null) return false;
            try
            {
                object cur = Get(e);
                object val = Coerce(e, cur, v);
                if (val == null)
                {
                    string d = e.Decl == null ? "" : e.Decl.ToLowerInvariant();
                    if (d.Contains("object") || d.Contains("vector")) Toast("「" + e.Name + "」是对象/坐标变量，修改器不写它");
                    else Toast("「" + e.Name + "」不是有效数值，没有写入");
                    return false;
                }
                if (Same(cur, val)) return true;      // 已经一样就不必再写
                var a = AssetOf(e.Group);
                if (a == null) { Log("写入失败：找不到变量组 " + e.Group); return false; }
                mgr.Set(a, e.Name, val);
                valCache.Remove(e.Key);
                if (Verify(e, val)) return true;

                // 没写进去：多半是读档后资产实例被换掉了，刷掉缓存再试一次
                assetMap.Remove(e.Group);
                a = AssetOf(e.Group);
                if (a != null)
                {
                    cur = Get(e);
                    val = Coerce(e, cur, v);
                    if (val != null)
                    {
                        mgr.Set(a, e.Name, val);
                        valCache.Remove(e.Key);
                        if (Verify(e, val)) { Log("资产已刷新并写入：" + e.Key + " = " + val); return true; }
                    }
                }
                Log("写入未生效：" + e.Key + " 目标=" + v + " 实际读回=" + (Get(e) == null ? "null" : Get(e).ToString()));
                return false;
            }
            catch (Exception ex) { Log("set " + e.Key + " -> " + v + " EX " + ex.Message); return false; }
        }

        bool Same(object cur, object val)
        {
            if (cur == null || val == null) return false;
            if (cur is bool && val is bool) return (bool)cur == (bool)val;
            if (cur is double && val is double) return Math.Abs((double)cur - (double)val) < 0.0000001;
            return string.Equals(cur.ToString(), val.ToString(), StringComparison.Ordinal);
        }

        // 写完回读，确认真的变了（旧版只看有没有抛异常，所以“写成功”其实可能是 0）
        bool Verify(Entry e, object val)
        {
            object now = Get(e);
            if (now == null || val == null) return false;
            if (val is bool)
            {
                if (now is bool) return (bool)now == (bool)val;
                if (now is double) return ((double)now != 0d) == (bool)val;   // 数字型开关也认
                return false;
            }
            if (val is double)
            {
                double d = (double)val;
                double n;
                if (now is double) n = (double)now;
                else if (now is bool) n = (bool)now ? 1d : 0d;
                else return false;
                if (Math.Abs(d) < 0.0000001) return Math.Abs(n) < 0.0001;
                return Math.Abs(n - d) <= Math.Max(0.0001, Math.Abs(d) * 0.000001);
            }
            if (val is string) return string.Equals(now.ToString(), val.ToString(), StringComparison.Ordinal);
            return string.Equals(now.ToString(), val.ToString(), StringComparison.Ordinal);
        }

        // 按“变量声明的类型”转换，值可能是 null（从没赋过值）也能判对；
        // 以前只看当前值类型，数字型开关收到 bool 就被判成非法，路线类修改因此一直不生效。
        object Coerce(Entry e, object cur, object v)
        {
            if (v == null) return null;
            string dt = (e != null && e.Decl != null) ? e.Decl.ToLowerInvariant() : "";
            if (dt.Contains("bool"))
            {
                bool b;
                return ToBool(v, out b) ? (object)b : null;
            }
            if (dt.Contains("number") || dt.Contains("int") || dt.Contains("float") || dt.Contains("double") || dt.Contains("decimal"))
                return ToNumber(v);
            if (dt.Contains("string") || dt.Contains("text"))
                return v.ToString();
            if (dt.Contains("game-object") || dt.Contains("gameobject") || dt.Contains("vector") || dt.Contains("texture") || dt.Contains("sprite"))
                return null;      // 对象/坐标类变量不能塞数字，写了会把引用清空，直接拒绝

            // 声明类型没取到：退回按当前值判断
            if (cur is bool) { bool b; return ToBool(v, out b) ? (object)b : null; }
            if (cur is double || cur is float || cur is int || cur is long || cur is decimal) return ToNumber(v);
            if (cur is string) return v.ToString();
            if (v is bool || v is double || v is int) return v;
            string str = v.ToString().Trim();
            double dd;
            if (double.TryParse(str, NumberStyles.Float, CultureInfo.InvariantCulture, out dd)) return dd;
            return str;
        }

        bool ToBool(object v, out bool b)
        {
            b = false;
            if (v is bool) { b = (bool)v; return true; }
            if (v is double || v is float || v is int || v is long) { b = Convert.ToDouble(v) != 0d; return true; }
            string s = v.ToString().Trim().ToLowerInvariant();
            if (s == "1" || s == "true" || s == "yes" || s == "on" || s == "开" || s == "是") { b = true; return true; }
            if (s == "0" || s == "false" || s == "no" || s == "off" || s == "关" || s == "否") { b = false; return true; }
            return false;
        }

        object ToNumber(object v)
        {
            if (v is double || v is float || v is int || v is long || v is decimal) return Convert.ToDouble(v);
            if (v is bool) return (bool)v ? 1d : 0d;      // 开关写法也能落到数字型变量
            double d;
            string s = v.ToString().Replace(",", "").Trim();
            if (double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out d)) return d;
            return null;
        }

        bool SetName(string name, object v, bool allGroups)
        {
            bool ok = false;
            var lst = EntriesOf(name);
            for (int i = 0; i < lst.Count; i++)
            {
                if (Set(lst[i], v)) ok = true;
                if (!allGroups) break;
            }
            return ok;
        }

        object GetName(string name)
        {
            var lst = EntriesOf(name);
            return lst.Count == 0 ? null : Get(lst[0]);
        }

        // ---------------- 快照 / 撤销
        void BeginSnap(string label)
        {
            if (inBatch) { snapLabel = label; return; }   // 批量预设只在最外层存一次，撤销才能真正整回
            snap = new List<KeyValuePair<Entry, object>>();
            snapLabel = label;
            for (int i = 0; i < all.Count; i++)
            {
                object v = Get(all[i]);
                if (v is bool || v is double || v is string)
                    snap.Add(new KeyValuePair<Entry, object>(all[i], v));
            }
        }

        void UndoSnap()
        {
            if (snap == null || snap.Count == 0) { Toast("没有可撤销的操作"); return; }
            int n = 0;
            for (int i = 0; i < snap.Count; i++)
            {
                object v = snap[i].Value;
                if (v is bool) { if (Set(snap[i].Key, (bool)v)) n++; }
                else if (v is double) { if (Set(snap[i].Key, (double)v)) n++; }
                else if (v is string) { if (Set(snap[i].Key, (string)v)) n++; }
            }
            string lbl = snapLabel;
            snap = null;
            Toast("已撤销「" + lbl + "」，还原 " + n + " 项");
        }

        // ---------------- 预设
        void PresetMoney()
        {
            BeginSnap("资金拉满");
            SetName("Cash", 9999999d, true);
            SetName("Cash-Before", 9999999d, true);
            SetName("Follower", 999999d, true);
            SetName("Subscriber", 99999d, true);
            SetName("Daily-Income", 9999d, true);
            SetName("Debt", 0d, true);
            Log("资金拉满：Cash=" + GetName("Cash") + " Cash-Before=" + GetName("Cash-Before") + " Follower=" + GetName("Follower"));
        }

        void PresetUnlock()
        {
            BeginSnap("全部解锁");
            int n = 0, skipped = 0;
            for (int i = 0; i < all.Count; i++)
            {
                var e = all[i];
                if (!IsUnlockName(e.Name)) continue;
                object cur = Get(e);
                if (!(cur is bool)) continue;
                if ((bool)cur) { skipped++; continue; }
                if (Set(e, true)) n++;
            }
            Toast("已解锁 " + n + " 项（原本已开 " + skipped + " 项），立刻生效");
        }

        void PresetStory(string route)
        {
            BeginSnap(route == "solo" ? "剧情全成功 + 路线全独享" : (route == "share" ? "剧情全成功 + 路线全共享" : "剧情全成功"));
            int done = 0, cleared = 0;
            // 只清“和角色有关”的失败/坏结局标记：主线标记（如 D-LEFT-FOREVER）和存档保护开关不能乱动，
            // 以前是全局按词根清，会把主线状态一起抹掉，读档后就容易出现剧情错乱。
            for (int i = 0; i < all.Count; i++)
            {
                var e = all[i];
                if (!IsBadName(e.Name) || !IsCharRelated(e.Name)) continue;
                object cur = Get(e);
                if (!(cur is bool)) continue;
                if ((bool)cur && Set(e, false)) cleared++;
            }
            for (int c = 0; c < Data.Chars.Length; c++)
            {
                var ch = Data.Chars[c];
                for (int k = 0; k < ch.Done.Length; k++)
                    if (SetName(ch.Done[k], true, true)) done++;
                for (int k = 0; k < ch.Fail.Length; k++)
                    if (SetName(ch.Fail[k], false, true)) cleared++;
            }
            if (route == "solo" || route == "share")
            {
                for (int c = 0; c < Data.Chars.Length; c++)
                {
                    var ch = Data.Chars[c];
                    string[] on = route == "solo" ? ch.Solo : ch.Share;
                    string[] off = route == "solo" ? ch.Share : ch.Solo;
                    if (on.Length == 0 && off.Length == 0) continue;
                    for (int k = 0; k < off.Length; k++) SetName(off[k], false, true);
                    for (int k = 0; k < on.Length; k++) SetName(on[k], true, true);
                }
            }
            string rn = route == "solo" ? "路线全独享" : (route == "share" ? "路线全共享" : "不改路线");
            Toast("剧情全成功：" + done + " 项完成，清掉失败/坏结局 " + cleared + " 项，" + rn);
        }

        void PresetAll()
        {
            inBatch = true;
            BeginSnap("一键全能");
            try
            {
                PresetMoney();
                PresetUnlock();
                PresetStory("solo");
            }
            finally { inBatch = false; }
            Toast("一键全能完成：资金 + 全解锁 + 剧情全成功 + 全独享（想反悔点「撤销上一次操作」可整回）");
        }

        bool IsUnlockName(string n)
        {
            string l = n.ToLowerInvariant();
            for (int i = 0; i < DangerBool.Length; i++) if (l == DangerBool[i]) return false;
            for (int i = 0; i < DangerNum.Length; i++) if (l == DangerNum[i]) return false;
            if (IsBadName(l)) return false;
            for (int i = 0; i < UnlockPat.Length; i++) if (l.Contains(UnlockPat[i])) return true;
            return false;
        }

        bool IsBadName(string n)
        {
            string l = n.ToLowerInvariant();
            for (int i = 0; i < BadPat.Length; i++) if (l.Contains(BadPat[i])) return true;
            return false;
        }

        // 这个变量是不是某个角色的剧情标记（用攻略里的角色关键字匹配），主线/系统开关不算
        bool IsCharRelated(string n)
        {
            string l = n.ToLowerInvariant();
            for (int c = 0; c < Data.Chars.Length; c++)
            {
                var ch = Data.Chars[c];
                for (int k = 0; k < ch.Match.Length; k++)
                {
                    string m = ch.Match[k];
                    if (!string.IsNullOrEmpty(m) && l.IndexOf(m.ToLowerInvariant(), StringComparison.Ordinal) >= 0) return true;
                }
            }
            return false;
        }

        // ---------------- 样式
        Texture2D Solid(Color c)
        {
            var t = new Texture2D(1, 1);
            t.SetPixel(0, 0, c);
            t.Apply();
            t.hideFlags = HideFlags.HideAndDontSave;
            return t;
        }

        void BuildStyles()
        {
            tBg = Solid(new Color(0.055f, 0.047f, 0.086f, 0.985f));
            tBtn = Solid(new Color(0.13f, 0.11f, 0.19f, 1f));
            tBtnH = Solid(new Color(0.21f, 0.17f, 0.30f, 1f));
            tBtnA = Solid(new Color(0.30f, 0.22f, 0.42f, 1f));
            tPri = Solid(new Color(0.55f, 0.20f, 0.72f, 1f));
            tPriH = Solid(new Color(0.68f, 0.28f, 0.88f, 1f));
            tBox = Solid(new Color(0.09f, 0.08f, 0.13f, 1f));
            tRow = Solid(new Color(0.10f, 0.085f, 0.15f, 1f));
            tRowOn = Solid(new Color(0.19f, 0.14f, 0.28f, 1f));

            sWin = new GUIStyle(GUI.skin.window);
            sWin.font = uiFont; sWin.fontSize = 15;
            sWin.normal.background = tBg;
            sWin.normal.textColor = new Color(0.95f, 0.92f, 1f);
            sWin.border = new RectOffset(10, 10, 34, 10);

            sTitle = new GUIStyle(GUI.skin.label);
            sTitle.font = uiFont; sTitle.fontSize = 18; sTitle.fontStyle = FontStyle.Bold;
            sTitle.normal.textColor = new Color(0.93f, 0.88f, 1f);

            sSub = new GUIStyle(GUI.skin.label);
            sSub.font = uiFont; sSub.fontSize = 12;
            sSub.normal.textColor = new Color(0.72f, 0.66f, 0.85f);

            sLbl = new GUIStyle(GUI.skin.label);
            sLbl.font = uiFont; sLbl.fontSize = 14;
            sLbl.normal.textColor = new Color(0.94f, 0.92f, 0.99f);
            sLbl.wordWrap = false;

            sSmall = new GUIStyle(sLbl);
            sSmall.fontSize = 12;
            sSmall.normal.textColor = new Color(0.70f, 0.65f, 0.80f);
            sSmall.wordWrap = false;

            sPara = new GUIStyle(sSmall);
            sPara.wordWrap = true;

            sBtn = new GUIStyle(GUI.skin.button);
            sBtn.font = uiFont; sBtn.fontSize = 13;
            sBtn.normal.background = tBtn; sBtn.hover.background = tBtnH;
            sBtn.active.background = tBtnA; sBtn.focused.background = tBtn;
            sBtn.normal.textColor = new Color(0.93f, 0.91f, 1f);
            sBtn.hover.textColor = Color.white;
            sBtn.active.textColor = Color.white;
            sBtn.border = new RectOffset(6, 6, 6, 6);
            sBtn.padding = new RectOffset(10, 10, 6, 6);

            sPriBtn = new GUIStyle(sBtn);
            sPriBtn.fontStyle = FontStyle.Bold;
            sPriBtn.normal.background = tPri;
            sPriBtn.hover.background = tPriH;
            sPriBtn.active.background = tPriH;
            sPriBtn.normal.textColor = Color.white;

            sTabOn = new GUIStyle(sBtn);
            sTabOn.fontSize = 14; sTabOn.fontStyle = FontStyle.Bold;
            sTabOn.normal.background = tPri; sTabOn.hover.background = tPriH;
            sTabOn.normal.textColor = Color.white;

            sTabOff = new GUIStyle(sBtn);
            sTabOff.fontSize = 14;

            sBox = new GUIStyle(GUI.skin.textField);
            sBox.font = uiFont; sBox.fontSize = 14;
            sBox.normal.background = tBox;
            sBox.normal.textColor = Color.white;
            sBox.focused.background = tBox;
            sBox.focused.textColor = Color.white;
            sBox.border = new RectOffset(6, 6, 6, 6);
            sBox.padding = new RectOffset(8, 8, 5, 5);

            sPh2 = new GUIStyle(sSmall);
            sPh2.normal.textColor = new Color(0.55f, 0.45f, 0.62f, 1f);

            sPh = new GUIStyle(sSmall);
            sPh.fontSize = 22; sPh.alignment = TextAnchor.MiddleCenter;
            sPh.normal.textColor = new Color(0.62f, 0.52f, 0.78f, 1f);

            sRow = new GUIStyle(GUI.skin.box);
            sRow.font = uiFont; sRow.fontSize = 13;
            sRow.normal.background = tRow;
            sRow.border = new RectOffset(4, 4, 4, 4);
            sRow.padding = new RectOffset(8, 8, 6, 6);

            sRowHi = new GUIStyle(sRow);
            sRowHi.normal.background = tRowOn;
        }

        // ---------------- 绘制
        void OnGUI()
        {
            if (!show) return;
            if (framesShown < 100000) framesShown++; GUI.depth = -1000;
            GUI.color = Color.white;
            GUI.backgroundColor = Color.white;
            GUI.contentColor = Color.white;
            try
            {
                if (sWin == null) BuildStyles();
                // 部分机器上游戏以 200% 缩放输出，IMGUI 坐标只有物理分辨率的一半：先估算实际可用逻辑尺寸
                if (uiK <= 1.01f)
                {
                    float dpi = Screen.dpi;
                    if (dpi >= 140f) uiK = Mathf.Clamp(dpi / 96f, 1f, 3f);
                }
                lw = Screen.width / uiK;
                lh = Screen.height / uiK;
                winW = Mathf.Min(940f, lw - 24f);
                winH = Mathf.Min(560f, lh - 24f);
                paraW = winW - 60f;
                if (!guiLogged)
                {
                    guiLogged = true;
                    Log("界面尺寸：Screen=" + Screen.width + "x" + Screen.height + " dpi=" + Screen.dpi.ToString("0") + " 推断缩放=" + uiK.ToString("0.00") + " 逻辑=" + lw.ToString("0") + "x" + lh.ToString("0"));
                }
                if (!placed)
                {
                    win.width = winW; win.height = winH;
                    win.x = Mathf.Max(8f, (lw - winW) * 0.5f);
                    win.y = Mathf.Max(8f, (lh - winH) * 0.5f);
                    placed = true;
                }
                win = GUILayout.Window(937701, win, DrawWindow, "STARMAKER 实时修改器   v1.5（运行中实时改）",
                    sWin, GUILayout.Width(winW), GUILayout.Height(winH));
                if (win.x + win.width > lw) win.x = Mathf.Max(0f, lw - win.width - 8f);
                if (win.y + win.height > lh) win.y = Mathf.Max(0f, lh - win.height - 8f);
                if (win.x < 0f) win.x = 0f;
                if (win.y < 0f) win.y = 0f;
            }
            catch (Exception e)
            {
                Log("OnGUI EX " + e);
                show = false;
            }
        }

        void DrawWindow(int id)
        {
            // 自己铺一层不透底的背景，避免游戏画面从窗口透出来
            if (tBg != null) GUI.DrawTexture(new Rect(0, 24, win.width, win.height - 24), tBg, ScaleMode.StretchToFill, false);
            GUILayout.BeginVertical(GUILayout.Width(paraW + 20f));
            GUILayout.BeginHorizontal();
            int tabBefore = tab;
            if (TabClicked("预设", tab == 0, 86)) tab = 0;
            if (TabClicked("变量", tab == 1, 86)) tab = 1;
            if (TabClicked("角色任务", tab == 2, 110)) tab = 2;
            if (TabClicked("关于", tab == 3, 80)) tab = 3;
            GUILayout.FlexibleSpace();
            GUILayout.Label(scanMsg, sSub);
            if (GUILayout.Button("重连", sBtn, GUILayout.Width(64))) { ready = false; scanT = 0f; }
            if (GUILayout.Button("关闭 F8", sBtn, GUILayout.Width(92))) show = false;
            GUILayout.EndHorizontal();
            if (tab != tabBefore) { scrollV = Vector2.zero; scrollC = Vector2.zero; }
            GUILayout.Space(8);

            if (!ready)
            {
                GUILayout.Space(40);
                GUILayout.Label("还没有连上游戏变量。", sLbl);
                GUILayout.Label("进入游戏、读取一个存档后会自动连接；也可以点右上角「重连」。", sSub);
                GUI.DragWindow(new Rect(0, 0, 10000, 28));
                GUILayout.EndVertical();
                return;
            }

            if (tab == 0) DrawPresets();
            else if (tab == 1) DrawVars();
            else if (tab == 2) DrawChars();
            else DrawAbout();

            if (statusT > 0f && !string.IsNullOrEmpty(status))
            {
                GUILayout.Space(6);
                GUILayout.Label("▸ " + status, sSub);
            }
            GUI.DragWindow(new Rect(0, 0, 10000, 28));
            GUILayout.EndVertical();
        }

        // 页签按钮：前 3 帧不响应点击，避免窗口重新获得焦点时的杂散 MouseDown 把页面莫名切走
        bool TabClicked(string text, bool on, float w)
        {
            bool hit = GUILayout.Button(text, on ? sTabOn : sTabOff, GUILayout.Width(w));
            return hit && framesShown > 2;
        }
        void DrawPresets()
        {
            scrollV = GUILayout.BeginScrollView(scrollV);
            GUILayout.Label("一键操作 · 直接写内存 · 点完当前画面立刻生效", sLbl);
            GUILayout.Space(8);
            if (GUILayout.Button("①  一键全能：资金 + 全解锁 + 剧情全成功 + 全独享      [F7]", sPriBtn, GUILayout.Height(46)))
                PresetAll();
            GUILayout.Space(8);
            GUILayout.BeginHorizontal();
            if (GUILayout.Button("②  资金拉满（安全上限）  [F9]", sBtn, GUILayout.Height(38))) PresetMoney();
            if (GUILayout.Button("③  全部解锁  [F10]", sBtn, GUILayout.Height(38))) PresetUnlock();
            GUILayout.EndHorizontal();
            GUILayout.Space(6);
            GUILayout.BeginHorizontal();
            if (GUILayout.Button("④  剧情全成功（清坏结局）", sBtn, GUILayout.Height(38))) PresetStory("");
            if (GUILayout.Button("⑤  路线全独享", sBtn, GUILayout.Height(38))) PresetStory("solo");
            if (GUILayout.Button("⑥  路线全共享", sBtn, GUILayout.Height(38))) PresetStory("share");
            GUILayout.EndHorizontal();
            GUILayout.Space(10);
            if (GUILayout.Button("↩  撤销上一次操作（整回到点击前的状态）", sBtn, GUILayout.Height(34))) UndoSnap();
            GUILayout.Space(12);
            if (GUILayout.Button(showHelp ? "▼  规则说明（点一下收起）" : "▶  规则说明（点一下展开）", sBtn, GUILayout.Height(30)))
                showHelp = !showHelp;
            if (!showHelp) { GUILayout.EndScrollView(); return; }
            GUILayout.Label("· ② 现金与结算基准都写 999.9 万（两套账一致，不会第二天回滚）；粉丝 99.9 万、订阅 9.99 万、日收入 9999、债务 0。", sPara, GUILayout.Width(paraW));
            GUILayout.Label("· ③ 只动「解锁 / 已购 / 已看 / 地点 / 服装 / 道具 / 画廊 / 成就」这类开关；失败、死亡、绑架、入狱等词根一律跳过。", sPara, GUILayout.Width(paraW));
            GUILayout.Label("· ④ 打开攻略收录的完成标记，关闭失败标记与坏结局，避免好结局与坏结局并存。", sPara, GUILayout.Width(paraW));
            GUILayout.Label("· 内存改动会在游戏自己保存时写进存档；想固定住，改完让游戏存一次即可。", sPara, GUILayout.Width(paraW));
            GUILayout.EndScrollView();
        }

        void DrawVars()
        {
            if (Time.unscaledTime - valCacheT > 0.35f) { valCache.Clear(); valCacheT = Time.unscaledTime; }

            GUILayout.BeginHorizontal();
            GUILayout.Label("搜索", sLbl, GUILayout.Width(44));
            string ns = GUILayout.TextField(search, sBox, GUILayout.Width(300));
            if (ns != search) { search = ns; varPage = 0; }
            if (GUILayout.Button("清空", sBtn, GUILayout.Width(56))) { search = ""; varPage = 0; }
            GUILayout.Label(string.IsNullOrEmpty(groupFilter) ? "分组：全部" : "分组：" + groupFilter, sLbl, GUILayout.Width(200));
            if (!string.IsNullOrEmpty(groupFilter) && GUILayout.Button("取消分组", sBtn, GUILayout.Width(80)))
            { groupFilter = ""; varPage = 0; }
            GUILayout.FlexibleSpace();
            GUILayout.Label("共 " + all.Count + " 项", sSub, GUILayout.Width(110));
            GUILayout.EndHorizontal();

            GUILayout.Space(4);
            GUILayout.BeginHorizontal();
            int perPage = 5;
            int gp = Math.Max(1, (groups.Count + perPage - 1) / perPage);
            if (groupPage >= gp) groupPage = gp - 1;
            if (groupPage < 0) groupPage = 0;
            if (GUILayout.Button("◀", sBtn, GUILayout.Width(28))) groupPage = (groupPage + gp - 1) % gp;
            for (int i = groupPage * perPage; i < groups.Count && i < groupPage * perPage + perPage; i++)
            {
                if (GUILayout.Button(groups[i], sBtn, GUILayout.Width(112)))
                { groupFilter = groups[i]; varPage = 0; }
            }
            if (GUILayout.Button("▶", sBtn, GUILayout.Width(28))) groupPage = (groupPage + 1) % gp;
            GUILayout.Label("分组 " + (groupPage + 1) + "/" + gp, sSub, GUILayout.Width(78));
            GUILayout.EndHorizontal();

            var list = Filtered();
            const int pageSize = 200;
            int pc = Math.Max(1, (list.Count + pageSize - 1) / pageSize);
            if (varPage >= pc) varPage = pc - 1;
            if (varPage < 0) varPage = 0;

            GUILayout.BeginHorizontal();
            GUILayout.Label("匹配 " + list.Count + " 项", sSub, GUILayout.Width(110));
            if (GUILayout.Button("◀ 上页", sBtn, GUILayout.Width(64))) { if (varPage > 0) varPage--; }
            GUILayout.Label("第 " + (varPage + 1) + "/" + pc + " 页", sSub, GUILayout.Width(84));
            if (GUILayout.Button("下页 ▶", sBtn, GUILayout.Width(64))) { if (varPage < pc - 1) varPage++; }
            GUILayout.Label("每页 " + pageSize + " 行，所有变量都能翻到（可搜中文释义）", sSub);
            GUILayout.EndHorizontal();

            scrollV = GUILayout.BeginScrollView(scrollV, GUILayout.Height(Mathf.Max(120f, winH - 196f)));
            int start = varPage * pageSize;
            int end = Math.Min(list.Count, start + pageSize);
            for (int i = start; i < end; i++)
            {
                var e = list[i];
                object v = CachedGet(e);
                bool isBool = v is bool;
                GUILayout.BeginHorizontal(selEntry == e ? sRowHi : sRow);
                GUILayout.Label(e.Group, sSub, GUILayout.Width(118));
                string tip = Hint(e.Name);
                GUILayout.Label(e.Name + (tip.Length > 0 ? "　" + tip : ""), sLbl, GUILayout.Width(500));
                GUILayout.Label(ValText(v), sLbl, GUILayout.Width(120));
                if (isBool)
                {
                    bool b = (bool)v;
                    if (GUILayout.Button(b ? "开 ✔" : "关 ✘", sBtn, GUILayout.Width(76)))
                    { Set(e, !b); selEntry = e; editText = b ? "关" : "开"; }
                }
                else
                {
                    if (GUILayout.Button("编辑", sBtn, GUILayout.Width(76)))
                    { selEntry = e; editText = v == null ? "" : v.ToString(); }
                }
                GUILayout.EndHorizontal();
            }
            GUILayout.EndScrollView();

            GUILayout.Space(4);
            if (selEntry != null)
            {
                object cv = CachedGet(selEntry);
                GUILayout.BeginHorizontal(sRow);
                GUILayout.Label("选中 " + selEntry.Key + " = " + ValText(cv) + "（" + DeclText(selEntry) + "）", sLbl, GUILayout.Width(470));
                editText = GUILayout.TextField(editText, sBox, GUILayout.Width(180));
                if (GUILayout.Button("写入", sPriBtn, GUILayout.Width(70))) ApplyText(selEntry, editText);
                if (GUILayout.Button("复制变量名", sBtn, GUILayout.Width(100)))
                { GUIUtility.systemCopyBuffer = selEntry.Name; Toast("已复制：" + selEntry.Name); }
                GUILayout.EndHorizontal();
            }
            else GUILayout.Label("点一行右侧的「编辑」改数值；开关类直接点开/关。", sSub);
        }

        string ValText(object v)
        {
            if (v == null) return "未设置";
            if (v is bool) return (bool)v ? "开 1" : "关 0";
            string s = v.ToString();
            return s.Length > 22 ? s.Substring(0, 22) + "…" : s;
        }

        string DeclText(Entry e)
        {
            string d = e == null ? "" : (e.Decl ?? "");
            return string.IsNullOrEmpty(d) ? "类型未知" : d;
        }

        object CachedGet(Entry e)
        {
            object v;
            if (e == null) return null;
            if (valCache.TryGetValue(e.Key, out v)) return v;
            v = Get(e);
            valCache[e.Key] = v;
            return v;
        }

        void DrawChars()
        {
            GUILayout.BeginHorizontal();
            GUILayout.Label("按角色改任务", sLbl, GUILayout.Width(100));
            charSearch = GUILayout.TextField(charSearch, sBox, GUILayout.Width(200));
            GUILayout.Label("（搜中文名 / 英文名）", sSub, GUILayout.Width(170));
            GUILayout.FlexibleSpace();
            if (GUILayout.Button("全部：任务成功", sBtn, GUILayout.Width(140), GUILayout.Height(28))) PresetStory("");
            if (GUILayout.Button("一键全独享", sPriBtn, GUILayout.Width(110), GUILayout.Height(28))) PresetStory("solo");
            if (GUILayout.Button("一键全共享", sBtn, GUILayout.Width(110), GUILayout.Height(28))) PresetStory("share");
            GUILayout.EndHorizontal();
            GUILayout.Space(6);
            scrollC = GUILayout.BeginScrollView(scrollC, GUILayout.Height(Mathf.Max(120f, winH - 140f)));
            string q = (charSearch ?? "").Trim().ToLowerInvariant();
            int rows = 0;
            for (int i = 0; i < Data.Chars.Length; i++)
            {
                var ch = Data.Chars[i];
                if (q.Length > 0 &&
                    ch.Cn.IndexOf(q, StringComparison.OrdinalIgnoreCase) < 0 &&
                    ch.En.ToLowerInvariant().IndexOf(q) < 0) continue;
                rows++;
                GUILayout.BeginHorizontal(sRow, GUILayout.Height(68));
                var tex = Portrait(ch.Key);
                if (tex != null)
                {
                    float ph = 62f;
                    float pw = Mathf.Clamp(ph * (float)tex.width / Mathf.Max(1, tex.height), 34f, 64f);
                    GUILayout.Label(tex, GUILayout.Width(pw), GUILayout.Height(ph));
                }
                else
                {
                    Rect pr = GUILayoutUtility.GetRect(46f, 62f, GUILayout.Width(46));
                    GUI.DrawTexture(pr, tBox);
                    GUI.Label(pr, ch.Cn.Substring(0, 1), sPh);
                }
                // 攻略里没有任何独立标记的角色（如妮娜护士），按钮点了也写不进东西，直接标明并禁用
                bool hasAny = ch.Done.Length + ch.Fail.Length + ch.Solo.Length + ch.Share.Length > 0;
                GUILayout.Label(ch.Cn, sLbl, GUILayout.Width(86));
                GUILayout.Label(ch.En, sSub, GUILayout.Width(96));
                GUILayout.Label(hasAny ? CharState(ch) : "任务：攻略里没有独立标记", hasAny ? sSmall : sPh2, GUILayout.Width(280));
                if (hasAny)
                {
                    if (GUILayout.Button(expandedChar == i ? "收起" : "分支", sBtn, GUILayout.Width(52)))
                        expandedChar = expandedChar == i ? -1 : i;
                    if (GUILayout.Button("成功", sBtn, GUILayout.Width(54))) CharApply(ch, "done");
                    if (GUILayout.Button("失败", sBtn, GUILayout.Width(54))) CharApply(ch, "fail");
                    if (GUILayout.Button("独享", sBtn, GUILayout.Width(54))) CharApply(ch, "solo");
                    if (GUILayout.Button("共享", sBtn, GUILayout.Width(54))) CharApply(ch, "share");
                }
                else GUILayout.Label("—", sSmall, GUILayout.Width(268));
                GUILayout.EndHorizontal();

                if (expandedChar == i)
                {
                    GUILayout.BeginVertical(sRow);
                    GUILayout.Label(ch.Cn + " / " + ch.En + "：每条分支都能单独开关（开＝成功/启用，关＝失败/停用）", sSmall);
                    DrawFlagBlock("任务完成分支", ch.Done);
                    DrawFlagBlock("任务失败分支", ch.Fail);
                    DrawFlagBlock("独享路线", ch.Solo);
                    DrawFlagBlock("共享路线", ch.Share);
                    GUILayout.EndVertical();
                }
            }
            if (rows == 0) GUILayout.Label("没有匹配的角色", sSub);
            GUILayout.EndScrollView();
        }

        void DrawFlagBlock(string title, string[] names)
        {
            if (names == null || names.Length == 0)
            {
                GUILayout.Label("· " + title + "：攻略里没有单独标记（点上面的整角色按钮即可）", sSmall);
                return;
            }
            // 先数出「游戏里真的有这个变量」的条数：攻略里的写法偶尔和游戏内变量名对不上，
            // 这种条目点了也写不进去，单独标出来，避免玩家以为按钮坏了。
            int valid = 0;
            for (int i = 0; i < names.Length; i++) if (EntriesOf(names[i]).Count > 0) valid++;
            string head = "· " + title + "（" + valid + " 条可改";
            if (valid != names.Length) head += "，另有 " + (names.Length - valid) + " 条游戏里没有对应标记";
            GUILayout.Label(head + "）", sLbl);
            for (int i = 0; i < names.Length; i++)
            {
                string n = names[i];
                var lst = EntriesOf(n);
                bool exists = lst.Count > 0;
                object v = exists ? CachedGet(lst[0]) : null;
                GUILayout.BeginHorizontal();
                GUILayout.Label(n, exists ? sSmall : sPh2, GUILayout.Width(330));
                string hint = exists ? Hint(n) : "游戏里没有这个标记，改不了";
                GUILayout.Label(hint.Length > 0 ? hint : "—", sSmall, GUILayout.Width(210));
                GUILayout.Label(exists ? ValText(v) : "—", sSmall, GUILayout.Width(80));
                if (exists)
                {
                    if (GUILayout.Button("开", sBtn, GUILayout.Width(44))) { if (!SetName(n, true, true)) Toast("「" + n + "」没有写入成功"); }
                    if (GUILayout.Button("关", sBtn, GUILayout.Width(44))) { if (!SetName(n, false, true)) Toast("「" + n + "」没有写入成功"); }
                }
                else GUILayout.Label("—", sSmall, GUILayout.Width(88));
                GUILayout.EndHorizontal();
            }
        }

        static readonly List<Entry> EmptyList = new List<Entry>();

        // ---------------- 立绘
        void LoadPortraits()
        {
            portraitsLoaded = true;
            try
            {
                var asm = Assembly.GetExecutingAssembly();
                var st = asm.GetManifestResourceStream("StarmakerLive.portraits.dat");
                if (st == null) { Log("立绘资源没打包进来（portraits.dat）"); return; }
                using (var sr = new StreamReader(st, Encoding.UTF8))
                {
                    string line;
                    while ((line = sr.ReadLine()) != null)
                    {
                        if (line.Length < 8) continue;
                        var parts = line.Split('\t');
                        if (parts.Length < 4) continue;
                        portraitB64[parts[0]] = parts[3];
                    }
                }
                Log("立绘已载入：" + portraitB64.Count + " 张");
            }
            catch (Exception e) { Log("立绘载入失败：" + e.Message); }
        }

        Texture2D Portrait(string key)
        {
            if (!portraitsLoaded) LoadPortraits();
            Texture2D t;
            if (portraitTex.TryGetValue(key, out t)) return t;
            string b64;
            if (!portraitB64.TryGetValue(key, out b64)) { portraitTex[key] = null; return null; }
            try
            {
                byte[] bytes = Convert.FromBase64String(b64);
                var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false);
                if (!tex.LoadImage(bytes)) { UnityEngine.Object.Destroy(tex); portraitTex[key] = null; return null; }
                tex.hideFlags = HideFlags.HideAndDontSave;
                tex.wrapMode = TextureWrapMode.Clamp;
                portraitTex[key] = tex;
                return tex;
            }
            catch (Exception e) { Log("立绘解码失败 " + key + "：" + e.Message); portraitTex[key] = null; return null; }
        }

        List<Entry> EntriesOf(string name)
        {
            List<Entry> lst;
            if (!string.IsNullOrEmpty(name) && nameMap.TryGetValue(name, out lst)) return lst;
            return EmptyList;
        }

        void DrawAbout()
        {
            scrollV = GUILayout.BeginScrollView(scrollV);
            GUILayout.Label("Starmaker 实时修改器  v1.5", sTitle);
            GUILayout.Space(6);
            GUILayout.Label("原理：通过 BepInEx 挂进游戏进程，直接调用 GameCreator 的全局变量管理器读写内存。", sLbl);
            GUILayout.Label("所以是真正的实时：改完当前画面立刻变，不需要重启游戏，也不需要重新读档。", sLbl);
            GUILayout.Space(8);
            GUILayout.Label("热键：F8 开关面板 ／ F7 一键全能 ／ F9 资金 ／ F10 全解锁", sSub);
            GUILayout.Label("改热键：BepInEx\\config\\starmaker.live.trainer.cfg", sSub);
            GUILayout.Label("日志：游戏根目录 live_trainer.log", sSub);
            GUILayout.Space(8);
            GUILayout.Label("和存档修改器的分工：", sLbl);
            GUILayout.Label("· 本插件＝运行中实时改（内存，立刻生效）", sPara, GUILayout.Width(paraW));
            GUILayout.Label("· Starmaker全能修改器.exe＝不装插件时改硬盘存档（重启读档生效），两者可同时用。", sPara, GUILayout.Width(paraW));
            GUILayout.Space(8);
            GUILayout.Label("注意：插件的改动在游戏保存时才会写进存档；如果游戏崩溃没保存，本次改动自然也不会留下。", sPara, GUILayout.Width(paraW));
            GUILayout.EndScrollView();
        }

        // ---------------- 角色
        string CharState(CharDef ch)
        {
            bool done = AnyTrue(ch.Done), fail = AnyTrue(ch.Fail);
            bool solo = AnyTrue(ch.Solo), share = AnyTrue(ch.Share);
            string r = solo && share ? "路线冲突" : (solo ? "独享" : (share ? "共享" : "未定"));
            if (done && fail) return "任务：成功+失败并存（冲突）｜" + r;
            if (done) return "任务：已完成（" + CountTrue(ch.Done) + "/" + ch.Done.Length + "）｜" + r;
            if (fail) return "任务：失败｜" + r;
            return "任务：未开始｜" + r;
        }

        int CountTrue(string[] names)
        {
            int n = 0;
            for (int i = 0; i < names.Length; i++) if (CachedTrue(names[i])) n++;
            return n;
        }

        bool AnyTrue(string[] names)
        {
            for (int i = 0; i < names.Length; i++) if (CachedTrue(names[i])) return true;
            return false;
        }

        // 只查名称索引 + 0.35 秒缓存，不再每帧把 1926 项全扫一遍（角色页以前会卡）
        bool CachedTrue(string name)
        {
            var lst = EntriesOf(name);
            if (lst.Count == 0) return false;
            object v = CachedGet(lst[0]);
            if (v is bool) return (bool)v;
            if (v is double) return (double)v != 0d;
            return false;
        }

        // 统计一项：写入成功 +1，失败/没有对应变量 +1 计数分开，提示如实反映
        int ApplyNames(string[] names, object v, ref int bad)
        {
            int ok = 0;
            if (names == null) return 0;
            for (int i = 0; i < names.Length; i++)
                if (SetName(names[i], v, true)) ok++; else bad++;
            return ok;
        }

        void CharApply(CharDef ch, string mode)
        {
            BeginSnap(ch.Cn + " / " + mode);
            int ok = 0, bad = 0;
            if (mode == "done")
            {
                ok += ApplyNames(ch.Fail, false, ref bad);
                ok += ApplyNames(ch.Done, true, ref bad);
                Toast(ch.Cn + "：任务已设为成功（写入 " + ok + " 项" + (bad > 0 ? "，" + bad + " 项没有对应变量" : "") + "）");
            }
            else if (mode == "fail")
            {
                if (ch.Fail.Length == 0) { Toast(ch.Cn + " 没有失败分支，只能用「成功」或清空进度"); return; }
                ok += ApplyNames(ch.Done, false, ref bad);
                ok += ApplyNames(ch.Fail, true, ref bad);
                Toast(ch.Cn + "：任务已设为失败（写入 " + ok + " 项" + (bad > 0 ? "，" + bad + " 项没有对应变量" : "") + "）");
            }
            else
            {
                string[] on = mode == "solo" ? ch.Solo : ch.Share;
                string[] off = mode == "solo" ? ch.Share : ch.Solo;
                if (on.Length == 0) { Toast(ch.Cn + " 没有" + (mode == "solo" ? "独享" : "共享") + "分支"); return; }
                ok += ApplyNames(off, false, ref bad);
                ok += ApplyNames(on, true, ref bad);
                Toast(ch.Cn + "：路线已设为" + (mode == "solo" ? "独享" : "共享") + "（写入 " + ok + " 项" + (bad > 0 ? "，" + bad + " 项没有对应变量" : "") + "）");
            }
        }
        // ---------------- 工具
        List<Entry> Filtered()
        {
            string s = search == null ? "" : search.Trim().ToLowerInvariant();
            if (cacheList != null && cacheCount == all.Count &&
                cacheSearch == s && cacheGroup == (groupFilter ?? ""))
                return cacheList;
            var list = new List<Entry>();
            for (int i = 0; i < all.Count; i++)
            {
                var e = all[i];
                if (!string.IsNullOrEmpty(groupFilter) && e.Group != groupFilter) continue;
                if (s.Length > 0)
                {
                    string l = e.Name.ToLowerInvariant();
                    if (l.IndexOf(s) < 0 && Hint(e.Name).IndexOf(s) < 0) continue;
                }
                list.Add(e);
            }
            cacheList = list; cacheSearch = s; cacheGroup = groupFilter ?? ""; cacheCount = all.Count;
            return list;
        }

        void ApplyText(Entry e, string txt)
        {
            object cur = Get(e);
            try
            {
                if (cur is bool)
                {
                    string t = (txt ?? "").Trim().ToLowerInvariant();
                    if (t != "1" && t != "0" && t != "true" && t != "false" && t != "开" && t != "关" && t != "on" && t != "off" && t != "是" && t != "否")
                    { Toast("这个开关只能填 开/关 或 true/false"); return; }
                    bool b = (t == "1" || t == "true" || t == "开" || t == "on" || t == "是");
                    Toast(Set(e, b) ? ("已写入 " + e.Name + " = " + b) : ("写入失败：" + e.Name));
                }
                else if (cur is double || cur is int || cur is long || cur is float)
                {
                    double d;
                    if (!double.TryParse((txt ?? "").Replace(",", "").Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out d))
                    { Toast("「" + (txt ?? "") + "」不是数字，没有写入（防止被写成 0）"); return; }
                    Toast(Set(e, d) ? ("已写入 " + e.Name + " = " + d.ToString("0.###")) : ("写入失败：" + e.Name));
                }
                else
                    Toast(Set(e, txt) ? ("已写入 " + e.Name + " = " + txt) : ("写入失败：" + e.Name));
            }
            catch (Exception ex) { Toast("写入失败：" + ex.Message); }
        }

        string Hint(string name)
        {
            if (name == null) return "";
            string got;
            if (hintCache.TryGetValue(name, out got)) return got;
            string l = name.ToLowerInvariant();
            string res = "";
            for (int i = 0; i < Data.Direct.GetLength(0); i++)
                if (string.Equals(l, Data.Direct[i, 0].ToLowerInvariant(), StringComparison.Ordinal)) { res = Data.Direct[i, 1]; break; }
            if (res.Length == 0)
                for (int i = 0; i < Data.Suffix.GetLength(0); i++)
                    if (l.EndsWith(Data.Suffix[i, 0].ToLowerInvariant(), StringComparison.Ordinal)) { res = Data.Suffix[i, 1]; break; }
            hintCache[name] = res;
            return res;
        }

        void Toast(string s)
        {
            status = s; statusT = 5f;
            Log(s);
        }

        void Log(string s)
        {
            try
            {
                Logger.LogInfo(s);
                File.AppendAllText(Path.Combine(Paths.GameRootPath, "live_trainer.log"),
                    DateTime.Now.ToString("HH:mm:ss ") + s + "\r\n", Encoding.UTF8);
            }
            catch { }
        }
    }
}



































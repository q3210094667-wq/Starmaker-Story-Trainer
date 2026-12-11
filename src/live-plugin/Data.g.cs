// 自动生成，勿手改
using System;

namespace StarmakerLive
{
    public class CharDef
    {
        public string Key, Cn, En;
        public string[] Match, Done, Solo, Share, Fail;
        public CharDef(string k, string cn, string en, string[] match, string[] done,
                       string[] solo, string[] share, string[] fail)
        { Key = k; Cn = cn; En = en; Match = match; Done = done; Solo = solo; Share = share; Fail = fail; }
    }

    public static class Data
    {
        public static readonly CharDef[] Chars = new CharDef[]{
            new CharDef("ana", "安娜", "Anna", new string[]{"anna"}, new string[]{"anna-liz-done","anna-playerbd-wardrobe-done","anna-firstrace","anna-parkbehindtree","anna-gym-first-time","anna-flowerfirsttalk"}, new string[]{}, new string[]{"anna-phoenix-path-start","anna-will-seduce-adrian","anna-agreedd-to-ken"}, new string[]{}),
            new CharDef("josef", "约瑟夫", "Josef", new string[]{"josef"}, new string[]{"josef-is-gone-talk-done-anna","josef-is-gone-talk-done-adrian","josef-smoke-catched"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("charlotte", "夏洛特", "Charlotte", new string[]{"charlotte"}, new string[]{"charlotte-sex-done","charlotte-titfuck-done","charlottestudio-firsttime","CharlotteFinalStage","charlotte-threesome"}, new string[]{"charlotte-romance-route","Charlotte-romanced"}, new string[]{"charlotte-casual-route"}, new string[]{}),
            new CharDef("ken", "肯", "Ken", new string[]{"ken"}, new string[]{"ken-photo-taken","ken-first-studio-visit","ken-anna-hardcore-done","ken-anna-softcore-done","ken-samantha-threesome-done","ken-actually-convinced","ken-can-swim"}, new string[]{"ken-only-photo-route"}, new string[]{"ken-sharing-route-start"}, new string[]{}),
            new CharDef("samantha", "萨曼莎", "Samantha", new string[]{"samantha"}, new string[]{"samantha-sex-done","samantha-fucked","samantha-first-talk","samantha-photo-1","samantha-beach-activated"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("adrian", "阿德里安", "Adrian", new string[]{"adrian"}, new string[]{"Adrian-mallquest-done","adrian-will-stay-start","adrian-vacation-unlocked","adrian-samantha-meeting","adrian-josef-fight"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("amelia", "阿米莉亚", "Amelia", new string[]{"amelia"}, new string[]{"amelia-first-sex","amelia-confession","amelia-romance-start","ameliawork-sex"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("gabriel", "加布里埃尔", "Gabriel", new string[]{"gabriel"}, new string[]{"gabriel-questline-done","gabriel-first-photo-shoot","gabriel-second-photo-shoot","gabriel-third-photoshoot","gabriel-threesome-done"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("kate", "凯特", "Kate", new string[]{"kate"}, new string[]{"kate-fucked","kate-first-time-at-home","kate-beach","kate-pub","kate-park","kate-spiritfightunlocked","kate-hang-enabled"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("alice", "爱丽丝", "Alice", new string[]{"alice"}, new string[]{"alice-sex-done","alice-club-first-talk-done","alice-publicpool-firstdone"}, new string[]{"alice-solo-done"}, new string[]{"alice-sharing-start","alice-shared-with-adrian"}, new string[]{}),
            new CharDef("norah", "诺拉", "Norah", new string[]{"norah"}, new string[]{"Norah-met","norah-poolmet","norah-titfuckdone"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("tristan", "特里斯坦", "Tristan", new string[]{"tristan"}, new string[]{"tristan-helped"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("isabella", "伊莎贝拉", "Isabella", new string[]{"isabella","iseballe"}, new string[]{"isabella-done","isabella-fucked","isabella-agreed-to-fuck"}, new string[]{"Iseballe-solo-fuck"}, new string[]{"isabella-d-invited"}, new string[]{}),
            new CharDef("liz", "丽兹", "Liz", new string[]{"liz"}, new string[]{"liz-threesome-done","liz-agreed"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("claudia", "克劳迪娅", "Claudia", new string[]{"claudia"}, new string[]{"claudia-firstmeeting","claudia-seduceddone","claudia-barfun"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("chloe", "克洛伊", "Chloe", new string[]{"chloe"}, new string[]{"Chloe-first-talk","chloe-and-anna-first-time","Chloe-Invitiation"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("phoenix", "菲尼克斯", "Phoenix", new string[]{"phoenix"}, new string[]{"phoenix-sex-done","phoenix-blowjob-done","phoenixyacht-firstsex","phoenixcharlotte-zurifirstsex"}, new string[]{}, new string[]{"phoenix-sex-path-start"}, new string[]{}),
            new CharDef("mario", "马里奥", "Mario", new string[]{"mario"}, new string[]{"mario-plan-completed","Mario-Plan-Agreed","Mario-Plan-revealed"}, new string[]{}, new string[]{}, new string[]{"Mario-Plan-Declined","Mario-In-Prison","Mario-dead"}),
            new CharDef("katarina", "卡塔琳娜", "Katarina", new string[]{"katarina"}, new string[]{"katarina-banged","katarina-player-friends"}, new string[]{}, new string[]{}, new string[]{"Katarina-Left"}),
            new CharDef("emma", "艾玛", "Emma", new string[]{"emma"}, new string[]{"emma-cryptidhuntquestdone","emma-first-time-sauna","emma-sex-first-time","emma-bigfootscenedone","emma-lizagscenedone","emma-alicescenedone"}, new string[]{"Emma-Betrays-Mario-Route"}, new string[]{}, new string[]{}),
            new CharDef("sofia", "索菲亚", "Sofia", new string[]{"sofia"}, new string[]{"sofia-saved","sofia-titfuck-done","sofia-thank-you-talk-done","sofiakidnapthanks"}, new string[]{}, new string[]{"Sofia-Sharing-Active"}, new string[]{"sofia-kidnapped","sofia-taken-by-mob","Sofia-Path-Declined"}),
            new CharDef("frost", "弗罗斯特医生", "Dr. Frost", new string[]{"doctorfrost","drfrost"}, new string[]{"doctorfrost-met","drfrost-feetdone"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("nina", "妮娜护士", "Nurse Nina", new string[]{"nina"}, new string[]{}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("evelyn", "伊芙琳", "Evelyn", new string[]{"evelyn"}, new string[]{"evelyn-aliensex","evelyn-impregnated","EvelynLab-Unlocked","evelyn-scifistore-unlocked"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("masterzhen", "真大师", "Master Zhen", new string[]{"masterzhen"}, new string[]{"masterzhen-accepted"}, new string[]{}, new string[]{}, new string[]{"masterzhen-declined"}),
            new CharDef("nyxara", "尼克斯菈", "Nyxara", new string[]{"nyxara"}, new string[]{"nyxara-perfectending","nyxara-revengetalkdone","nyxara-free"}, new string[]{}, new string[]{}, new string[]{"nyxara-trapped"}),
            new CharDef("zuri", "祖莉", "Zuri", new string[]{"zuri"}, new string[]{"zuri-sex-done","zuri-convinced","zurijoey-threesomedone"}, new string[]{"Zuri-Solo-Bang-Done"}, new string[]{}, new string[]{}),
            new CharDef("hania", "哈尼娅", "Hania", new string[]{"hania"}, new string[]{}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("river", "里弗", "River", new string[]{"river","rive-"}, new string[]{"river-sex-done","river-blowjob-done","river-threesome-first-time","river-thr-done","River-Kissed"}, new string[]{"river-slut-route","rive-girl-route"}, new string[]{"Riverphoenix-enabled"}, new string[]{}),
            new CharDef("himari", "希玛丽", "Himari", new string[]{"himari","rachimari"}, new string[]{"himari-questdone","himari-firstrace","Himari-Converted"}, new string[]{}, new string[]{}, new string[]{"himari-questfailed"}),
            new CharDef("zero", "零小姐", "Ms. Zero", new string[]{"zero"}, new string[]{"zero-first-time"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("tasha", "塔莎", "Tasha", new string[]{"tasha"}, new string[]{"tasha-quest-done","tasha-sex-done","tasha-blowjob-done","tasha-jasper-quest"}, new string[]{}, new string[]{}, new string[]{"tasha-hates-you"}),
            new CharDef("toni", "托尼", "Toni", new string[]{"toni"}, new string[]{"toni-sexdone","toni-freed","tonihome-visited","toni-lovepath"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("celeste", "塞莱斯特", "Celeste", new string[]{"celeste"}, new string[]{"celeste-quest-done","celeste-firstvisit","celeste-starconfirsttime"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("kirby", "柯比", "Kirby", new string[]{"kirby","bafa-kirby"}, new string[]{"KirbyFirstTimeMilked"}, new string[]{"bafa-kirbyloveroute"}, new string[]{}, new string[]{}),
            new CharDef("roxy", "罗克茜", "Roxy", new string[]{"roxy"}, new string[]{"roxy-sex-done","Roxy-Banged","roxy-met"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("astrid", "阿斯特丽德", "Astrid", new string[]{"astrid"}, new string[]{"Astrid-VampireQuestDone","astrid-analdone","Astrid-photoqueststart"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("vanessa", "凡妮莎", "Vanessa", new string[]{"vanessa"}, new string[]{"vanessa-banged","vanessa-firsttimelibrarysex","vanessa-caught"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("nadia", "娜迪亚", "Nadia", new string[]{"nadia"}, new string[]{"nadia-handjobdone","nadia-milkshakedone"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("leilani", "莱拉尼", "Leilani", new string[]{"leilani"}, new string[]{"leilanisexdone","leilani-met"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("freya", "弗雷娅", "Freya", new string[]{"freya"}, new string[]{"freya-met","freyaliamfirsttalk"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("riku", "利库", "Riku", new string[]{"riku"}, new string[]{"riku-boobs-shown"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("chihiro", "千寻", "Chihiro", new string[]{"chihiro"}, new string[]{}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("mei", "梅", "Mei", new string[]{"mei"}, new string[]{"meisecondscene-done","meifirstsubwayposttalkdone"}, new string[]{}, new string[]{}, new string[]{}),
            new CharDef("sakura", "樱", "Sakura", new string[]{"sakura"}, new string[]{}, new string[]{}, new string[]{}, new string[]{}),
        };

        // 变量名后缀 → 中文释义
        public static readonly string[,] Suffix = new string[,]{
            {"-questdone", "任务完成标记"},
            {"-questfailed", "任务失败标记"},
            {"-sharing", "共享路线"},
            {"-solo", "独享路线"},
            {"-route", "剧情路线"},
            {"-romance", "恋爱线"},
            {"-heart-status", "好感等级"},
            {"-lovepath", "恋爱路线"},
            {"-inlove", "是否相爱"},
            {"-romanced", "已攻略"},
            {"-friendzoned", "被发好人卡"},
            {"-friends", "朋友关系"},
            {"-dating", "交往中"},
            {"-kissed", "已接吻"},
            {"-done", "事件完成标记"},
            {"-failed", "事件失败标记"},
            {"-start", "事件开始标记"},
            {"-met", "已认识标记"},
            {"-firsttime", "首次触发"},
            {"-first", "首次触发标记"},
            {"-talk", "对话事件"},
            {"-seen", "是否已看过"},
            {"-unlocked", "是否已解锁"},
            {"-unlock", "是否已解锁"},
            {"-photo", "拍照事件"},
            {"-gift", "礼物事件"},
            {"-invited", "是否已邀请"},
            {"-active", "是否激活"},
            {"-path", "路线标记"},
            {"-level", "等级"},
            {"-trapped", "被困状态"},
            {"-hates-you", "是否讨厌你"},
            {"-prison", "是否入狱"},
            {"-left", "是否已离开"},
            {"-betrays", "背叛事件"},
        };

        // 常见直译
        public static readonly string[,] Direct = new string[,]{
            {"cash", "现金余额（元）"},
            {"cash-before", "修改前现金（元）"},
            {"follower", "粉丝数"},
            {"subscriber", "订阅数"},
            {"debt", "债务（需还清）"},
            {"day", "游戏内天数"},
            {"dayspassed", "已过天数"},
            {"daily-income", "每日收入"},
            {"income", "收入"},
            {"active-ending", "当前结局编号"},
            {"random-music", "随机音乐开关值"},
            {"selected-car", "当前选中的车"},
            {"active-menu", "当前菜单页"},
            {"active-store", "当前商店页"},
            {"g-ach-unlocked", "已解锁成就数"},
            {"dialoguevariation", "对话变体编号"},
            {"inside-dialogue-variable-short", "对话内部变量"},
            {"follower-goal", "粉丝目标"},
            {"money-spent", "累计花费"},
            {"photos-shown-ken", "给肯看过的照片数"},
            {"frank-count", "弗兰克计数"},
            {"sub-goal", "订阅目标"},
            {"game-difficulty", "难度"},
        };
    }
}

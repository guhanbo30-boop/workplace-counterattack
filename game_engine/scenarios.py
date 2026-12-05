"""
Handcrafted Scenarios & Custom Character Scenario Builder for 《职场反杀局》 (Workplace Counterattack).
Every scenario has unique personality, environment, opening sequence, BGM, evidence cards,
tactical counters, secondary objective indicator, and contextual dialogue intelligence.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

TACTIC_CATALOG: Dict[str, Dict[str, Any]] = {
    "data_evidence": {
        "id": "data_evidence",
        "name": "数据举证",
        "en": "Data & Proof",
        "icon": "📊",
        "desc": "以事实、业绩数字与书面留痕正面压制话术漏洞",
        "color": "#38BDF8",
    },
    "reverse_question": {
        "id": "reverse_question",
        "name": "反客为主",
        "en": "Reverse Inquiry",
        "icon": "🎯",
        "desc": "连续追问具体细节与兑现标准，让空话无处遁形",
        "color": "#A855F7",
    },
    "firm_boundary": {
        "id": "firm_boundary",
        "name": "底线施压",
        "en": "Firm Boundary",
        "icon": "🛡️",
        "desc": "冷静亮出原则、契约条款或替代选项，建立谈判筹码",
        "color": "#F43F5E",
    },
    "empathy_pivot": {
        "id": "empathy_pivot",
        "name": "情感共情",
        "en": "Empathy Pivot",
        "icon": "🤝",
        "desc": "先顺势肯定对方立场再反转落回诉求，化解正面冲突",
        "color": "#10B981",
    },
    "witty_defuse": {
        "id": "witty_defuse",
        "name": "幽默破冰",
        "en": "Witty Defuse",
        "icon": "⚡",
        "desc": "四两拨千斤拆解画饼与荒诞需求，精准控场并减压",
        "color": "#F59E0B",
    },
}

BUILT_IN_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "salary": {
        "id": "salary",
        "code": "SCENARIO A",
        "title": "加薪拉锯战",
        "english_title": "The Salary Negotiation Battle",
        "tagline": "拆穿“明年给你画的大饼”，把口头期许变成实打实的涨薪数字。",
        "is_premium": False,
        "required_entitlement": None,
        "product_id": None,
        "difficulty_stars": 2,
        "difficulty_label": "进阶博弈",
        "max_rounds": 8,
        "theme_color": "#F59E0B",
        "theme_secondary": "#B45309",
        "background": "/assets/backgrounds/bg_office.jpg",
        "bgm": "bgm_salary",
        "opponent": {
            "id": "boss_zhou",
            "name": "周明轩",
            "nickname": "画饼大师 · 周总",
            "role": "产品研发部高级总监",
            "avatar_prefix": "/assets/characters/boss_zhou",
            "tags": ["预算冻结", "未来期权", "情怀PUA", "横向对比"],
            "persona_prompt": "精明圆滑的职场高管，擅长用大环境不好、部门预算受限、年底晋升画饼、团队感情牌和同事对比来压低员工涨薪幅度，但面对硬核ROI数据和外部筹码时会明显慌乱。",
            "weakness_tactics": ["data_evidence", "firm_boundary"],
            "resistant_tactics": ["empathy_pivot"],
        },
        "objective": {
            "key": "salary_pct",
            "label": "争取涨薪幅度",
            "unit": "%",
            "direction": "up",
            "initial": 0,
            "target": 15,
            "stretch": 25,
            "description": "在 8 回合内将周总认可的涨薪幅度推升至 +15% 以上，或击溃其全部画饼防线（破防度 100%）。",
        },
        "opening_sequence": [
            {
                "speaker": "system",
                "text": "傍晚六点半，落日斜照进 28 楼总监办公室。你拿着过去一年核心项目 S 级绩效单，推开了周明轩办公室的门……",
            },
            {
                "speaker": "opponent",
                "emotion": "confident",
                "text": "来啦，坐！咖啡自己倒。你这一年的辛苦我都看在眼里——说实话，我一直把你当成部门未来的核心骨干来培养。不过嘛，今年大环境你也清楚，集团预算卡得死，谈钱太伤感情，不如咱们聊聊你明年带团队的大格局？",
            },
        ],
        "evidence_cards": [
            {
                "id": "ev_revenue",
                "title": "核心项目营收报表",
                "tag": "硬核业绩",
                "summary": "你主导的模块使部门 Q1-Q4 营收同比增长 38%，直接多赚 460 万。",
                "best_tactic": "data_evidence",
                "power": 18,
                "obj_bonus": 6,
            },
            {
                "id": "ev_market",
                "title": "行业薪酬调研报告",
                "tag": "市场定价",
                "summary": "权威猎头报告显示：你当前薪资低于同岗市场中位值 24%。",
                "best_tactic": "reverse_question",
                "power": 15,
                "obj_bonus": 5,
            },
            {
                "id": "ev_s_email",
                "title": "去年 S 级绩效与邮件承诺",
                "tag": "白纸黑字",
                "summary": "周总去年 11 月亲笔邮件：“项目落地达标后，今年调薪优先向你倾斜。”",
                "best_tactic": "firm_boundary",
                "power": 20,
                "obj_bonus": 7,
            },
            {
                "id": "ev_offer",
                "title": "外部竞品高薪意向函",
                "tag": "王炸筹码",
                "summary": "头部竞品开出 +30% 薪资的口头意向（建议后半程破防 >35% 时打出效果翻倍）。",
                "best_tactic": "firm_boundary",
                "power": 24,
                "obj_bonus": 9,
            },
        ],
        "quick_actions": [
            {"label": "晒业绩算ROI", "tactic": "data_evidence", "prompt": "周总，格局和回报并不冲突。过去一年我负责的核心模块帮部门多创收38%，按投入产出比算，给我调薪20%对公司反而是最划算的投资。"},
            {"label": "追问兑现时间", "tactic": "reverse_question", "prompt": "谢谢周总看重我带团队的潜力！那您说的晋升和调薪，具体考核指标、审批节点和书面兑现时间是哪个月呢？"},
            {"label": "拆解预算话术", "tactic": "witty_defuse", "prompt": "周总，我特别理解预算紧张，所以我没打算全靠情怀发电——咱们可以把我帮公司省下的外包成本拿出一小部分，刚好覆盖这次调薪。"},
        ],
    },
    "interview": {
        "id": "interview",
        "code": "SCENARIO B",
        "title": "反向面试局",
        "english_title": "Reverse Interview",
        "tagline": "化身毒舌面试官，戳穿“赋能闭环抓手”背后的简历水分。",
        "is_premium": False,
        "required_entitlement": None,
        "product_id": None,
        "difficulty_stars": 2,
        "difficulty_label": "侦探拆解",
        "max_rounds": 8,
        "theme_color": "#38BDF8",
        "theme_secondary": "#2563EB",
        "background": "/assets/backgrounds/bg_interview.jpg",
        "bgm": "bgm_interview",
        "opponent": {
            "id": "candidate_lin",
            "name": "林浩然",
            "nickname": "赋能大师 · 林总监",
            "role": "应聘高级增长专家的神秘候选人",
            "avatar_prefix": "/assets/characters/candidate_lin",
            "tags": ["黑话轰炸", "功劳嫁接", "模糊数据", "概念偷换"],
            "persona_prompt": "极度自信的包装型求职者，满口“底层逻辑、抓手、赋能、生态闭环、颗粒度”，喜欢把团队功劳说成自己从0到1主导，遇到具体数字、技术细节或时间线追问就会开始心虚结巴。",
            "weakness_tactics": ["reverse_question", "data_evidence"],
            "resistant_tactics": ["witty_defuse"],
        },
        "objective": {
            "key": "credibility_drop",
            "label": "挤干简历水分",
            "unit": "%",
            "direction": "up",
            "initial": 0,
            "target": 80,
            "stretch": 100,
            "description": "通过细节追问与证据核验，在 8 回合内将候选人的水分揭露度推升至 80% 以上（剩余可信度 ≤ 20%）。",
        },
        "opening_sequence": [
            {
                "speaker": "system",
                "text": "上午十点，透明玻璃面试间。眼前这位索薪 60K 的候选人林浩然，简历上赫然写着“3 个月从 0 到 1 打造千万级 DAU 商业闭环”……",
            },
            {
                "speaker": "opponent",
                "emotion": "confident",
                "text": "面试官你好！看了贵司的业务矩阵，我觉得咱们非常有缘。我在上家大厂就是核心抓手，用组合拳打通了私域到公域的底层赋能链路，三个月就拉齐了千万级颗粒度！请问贵司能给我多大授权空间？",
            },
        ],
        "evidence_cards": [
            {
                "id": "ev_timeline",
                "title": "简历时间线漏洞",
                "tag": "时间矛盾",
                "summary": "他宣称主导的千万级项目上线于 2024 年 3 月，但他入职时间是 2024 年 6 月。",
                "best_tactic": "reverse_question",
                "power": 20,
                "obj_bonus": 22,
            },
            {
                "id": "ev_portfolio",
                "title": "作品集元数据核验",
                "tag": "真实性校验",
                "summary": "他提交的架构图与公开行业白皮书第 42 页一模一样，连错别字都没改。",
                "best_tactic": "data_evidence",
                "power": 22,
                "obj_bonus": 24,
            },
            {
                "id": "ev_refcheck",
                "title": "前同事背调纪要",
                "tag": "侧面证言",
                "summary": "前项目组负责人证实：林浩然当时只负责整理周报和订会议室。",
                "best_tactic": "firm_boundary",
                "power": 21,
                "obj_bonus": 23,
            },
            {
                "id": "ev_whiteboard",
                "title": "现场白板实战拆解题",
                "tag": "硬核压力测",
                "summary": "请他不用任何黑话，现场写出漏斗转化率计算公式与埋点归因方案。",
                "best_tactic": "reverse_question",
                "power": 18,
                "obj_bonus": 19,
            },
        ],
        "quick_actions": [
            {"label": "禁止黑话翻译", "tactic": "reverse_question", "prompt": "林先生，咱们先不聊赋能和抓手。请用大白话告诉我：这个千万级项目里，你亲手写的方案、负责的指标和最终归因数据分别是什么？"},
            {"label": "核对具体指标", "tactic": "data_evidence", "prompt": "三个月千万 DAU 的获客成本 CAC、次日留存和转化漏斗分别是多少？团队一共几个人，你汇报给谁？"},
            {"label": "幽默戳破包装", "tactic": "witty_defuse", "prompt": "听起来你的颗粒度已经精细到分子级了——不过咱们岗位需要真干活的人，能举一个你亲自踩过坑、最后自己修好的具体案例吗？"},
        ],
    },
    "blame": {
        "id": "blame",
        "code": "SCENARIO C · PREMIUM",
        "title": "甩锅风暴眼",
        "english_title": "The Blame-Shifting Manager",
        "tagline": "上线事故爆发，主管当众甩锅！用时间戳与证据链绝地翻盘。",
        "is_premium": True,
        "required_entitlement": "scenario:blame",
        "product_id": "scenario_blame",
        "difficulty_stars": 4,
        "difficulty_label": "高能惊悚",
        "max_rounds": 8,
        "theme_color": "#F43F5E",
        "theme_secondary": "#BE123C",
        "background": "/assets/backgrounds/bg_workspace.jpg",
        "bgm": "bgm_blame",
        "opponent": {
            "id": "manager_chen",
            "name": "陈美琳",
            "nickname": "太极宗师 · 陈主管",
            "role": "项目交付部负责人",
            "avatar_prefix": "/assets/characters/manager_chen",
            "tags": ["抢先定调", "口头免责", "选择性失忆", "扣大帽子"],
            "persona_prompt": "冷峻精明的部门主管，项目上线出事故后第一时间在复盘会上把锅甩给执行负责人，擅长说“我当时只是建议”、“你作为执行人没有对齐”、“怎么不早点同步”，极度忌惮白纸黑字的留痕和审批记录。",
            "weakness_tactics": ["data_evidence", "firm_boundary"],
            "resistant_tactics": ["empathy_pivot", "witty_defuse"],
        },
        "objective": {
            "key": "exoneration",
            "label": "责任澄清度",
            "unit": "%",
            "direction": "up",
            "initial": 15,
            "target": 85,
            "stretch": 100,
            "description": "在大老板旁听的事故复盘会上，于 8 回合内将责任澄清度推升至 85% 以上，彻底粉碎陈主管的甩锅链条。",
        },
        "opening_sequence": [
            {
                "speaker": "system",
                "text": "暴雨夜，项目作战室告警红灯闪烁。双十一大促模块线上崩溃 40 分钟，高层紧急复盘会刚开始，陈美琳抢先按亮了投影仪……",
            },
            {
                "speaker": "opponent",
                "emotion": "confident",
                "text": "各位领导，这次事故我负管理督导责任，但核心执行链路一直是由你全权负责的。上线前我就反复强调过稳定性第一，你执意赶进度、没做好充分验证，现在出了这么大纰漏，你总得给团队一个交代吧？",
            },
        ],
        "evidence_cards": [
            {
                "id": "ev_warning_mail",
                "title": "上线前 10 天风险预警邮件",
                "tag": "铁证时间戳",
                "summary": "邮件明确标红了压测缺口与崩溃风险，并抄送了陈美琳本人，显示“已读未复”。",
                "best_tactic": "data_evidence",
                "power": 22,
                "obj_bonus": 22,
            },
            {
                "id": "ev_change_order",
                "title": "强行跳过 QA 审批单",
                "tag": "签字原件",
                "summary": "陈美琳亲笔电子签批：“为赶汇报节点，灰度测试压缩为 0，直接全量发布。”",
                "best_tactic": "firm_boundary",
                "power": 25,
                "obj_bonus": 26,
            },
            {
                "id": "ev_minutes",
                "title": "需求评审会议纪要截图",
                "tag": "群聊留痕",
                "summary": "你提出延期 2 天修复隐患，陈美琳回复：“出问题算我的，按我说的发。”",
                "best_tactic": "reverse_question",
                "power": 21,
                "obj_bonus": 20,
            },
            {
                "id": "ev_rollback",
                "title": "被拦截的应急回滚预案",
                "tag": "止损证明",
                "summary": "事故爆发第 3 分钟你即申请一键回滚，被陈美琳以“影响演示面子”叫停 35 分钟。",
                "best_tactic": "data_evidence",
                "power": 24,
                "obj_bonus": 24,
            },
        ],
        "quick_actions": [
            {"label": "还原时间线事实", "tactic": "data_evidence", "prompt": "陈主管，复盘应该对齐事实而不是情绪。上线前10天我就发了标红风险邮件并建议延期，所有审批记录都在系统里，要不要现在投屏核对？"},
            {"label": "追问拍板决策人", "tactic": "reverse_question", "prompt": "您说是我执意赶进度，请问跳过灰度测试直接全量发布的电子审批流，最终是谁点击的“强制通过”？"},
            {"label": "聚焦止损划清界限", "tactic": "firm_boundary", "prompt": "我愿意为我职权范围内的执行细节负责，但强行砍掉测试和拦截回滚的决策指令并非我签发，我拒绝承担不实归责。"},
        ],
    },
    "client": {
        "id": "client",
        "code": "SCENARIO D · PREMIUM",
        "title": "甲方修罗场",
        "english_title": "The Impossible Client",
        "tagline": "既要“五彩斑斓的黑”，又要预算打三折明天上线？守住专业与底价！",
        "is_premium": True,
        "required_entitlement": "scenario:client",
        "product_id": "scenario_client",
        "difficulty_stars": 4,
        "difficulty_label": "荒诞高压",
        "max_rounds": 8,
        "theme_color": "#A855F7",
        "theme_secondary": "#7E22CE",
        "background": "/assets/backgrounds/bg_meeting.jpg",
        "bgm": "bgm_client",
        "opponent": {
            "id": "client_gu",
            "name": "顾霆锋",
            "nickname": "五彩斑斓黑 · 顾老板",
            "role": "璀璨星海集团董事长",
            "avatar_prefix": "/assets/characters/client_gu",
            "tags": ["无限改稿", "预算腰斩", "明天就要", "下个大单画饼"],
            "persona_prompt": "浮夸难缠的霸道甲方老板，张口就是“我要一种大气又低调、简约又奢华、五彩斑斓的黑”，一边连续改了七版需求一边要把12万预算砍到3万，还要求明早9点交付，爱拿“以后还有几百万大单”当诱饵。",
            "weakness_tactics": ["firm_boundary", "witty_defuse"],
            "resistant_tactics": ["empathy_pivot"],
        },
        "objective": {
            "key": "budget_k",
            "label": "挽回项目预算",
            "unit": "千元",
            "direction": "up",
            "initial": 30,
            "target": 95,
            "stretch": 120,
            "description": "在 8 回合内将顾老板的认可预算从 30 千元挽回至 95 千元以上，并确立合理的交付周期边界。",
        },
        "opening_sequence": [
            {
                "speaker": "system",
                "text": "晚间八点，顶层奢华大理石会议室。原定 12 万预算、3 轮修改的品牌全案，已经被甲方顾老板改了整整 7 稿……",
            },
            {
                "speaker": "opponent",
                "emotion": "confident",
                "text": "哎呀，你这第 7 版还是差点感觉！我要的是那种低调中带着张扬的五彩斑斓黑！另外财务说这单先按 3 万块走，明早九点前把新动画也顺手做了吧——别计较这点小钱，做好了我明年还有五百万的大单全交给你！",
            },
        ],
        "evidence_cards": [
            {
                "id": "ev_sow",
                "title": "原始合同 SOW 范围条款",
                "tag": "契约底线",
                "summary": "双方盖章合同第 4.2 条明确约定：含 3 轮修改，超出每轮按 15% 核算变更费。",
                "best_tactic": "firm_boundary",
                "power": 22,
                "obj_bonus": 22,
            },
            {
                "id": "ev_hours",
                "title": "7 轮变更工时明细账单",
                "tag": "成本透明",
                "summary": "团队已额外投入 142 小时（折合人力成本 6.4 万），全有每日签收记录。",
                "best_tactic": "data_evidence",
                "power": 20,
                "obj_bonus": 20,
            },
            {
                "id": "ev_competitor",
                "title": "同行 4A 报价与排期单",
                "tag": "市场参照",
                "summary": "同级别方案市场均价 28 万起、工期 6 周，连加急费都不止 3 万。",
                "best_tactic": "reverse_question",
                "power": 19,
                "obj_bonus": 18,
            },
            {
                "id": "ev_phase1",
                "title": "第一阶段验收签字确认函",
                "tag": "锁定基线",
                "summary": "顾老板本人已签字确认第 3 版视觉方向，后续新增动画属于独立增项。",
                "best_tactic": "firm_boundary",
                "power": 23,
                "obj_bonus": 24,
            },
        ],
        "quick_actions": [
            {"label": "亮合同划红线", "tactic": "firm_boundary", "prompt": "顾总，商业合作靠契约长久。原合同约定12万含3轮修改，现在已改7版且新增动画，3万连基础人力成本都覆盖不了，我们必须按变更条款分级报价。"},
            {"label": "幽默拆解需求", "tactic": "witty_defuse", "prompt": "顾总，“五彩斑斓黑”和“明早九点交付”在物理上就像让法拉利按共享单车价格连夜手搓——您选质量、速度还是预算？我们保两项，给您出最稳的方案！"},
            {"label": "反问未来大单", "tactic": "reverse_question", "prompt": "顾总，五百万大单我们特别期待！但连这一单12万的合同契约都无法按约结算，我怎么敢相信明年的五百万不是更大的亏空呢？"},
        ],
    },
}

PERSONALITY_PRESETS: Dict[str, Dict[str, Any]] = {
    "empty_promise": {
        "id": "empty_promise",
        "name": "画饼大师",
        "en": "The Empty-Promise Boss",
        "traits": ["未来期权画饼", "强调大格局", "谈钱伤感情"],
        "style": "语气温和但滴水不漏，总把实际利益推到“明年”或“上市后”",
        "catchphrases": ["年轻人不要太计较眼前得失", "我一直把你当核心培养", "大环境不好大家共克时艰"],
        "weakness_tactics": ["data_evidence", "firm_boundary"],
        "avatar_base": "boss_zhou",
    },
    "micromanager": {
        "id": "micromanager",
        "name": "微管理狂魔",
        "en": "The Micromanager",
        "traits": ["像素级指手画脚", "每小时催进度", "拒绝授权"],
        "style": "紧迫感极强，反复质疑细节，要求每一步都按他的模板汇报",
        "catchphrases": ["这个字体能不能再往左移一像素", "半小时后给我看最新进度", "你为什么不先请示我"],
        "weakness_tactics": ["firm_boundary", "reverse_question"],
        "avatar_base": "manager_chen",
    },
    "blame_shifter": {
        "id": "blame_shifter",
        "name": "甩锅太极手",
        "en": "The Blame Shifter",
        "traits": ["选择性失忆", "功劳归己责任归人", "口头免责"],
        "style": "冷静推诿，擅长把管理决策失误包装成下属执行不力",
        "catchphrases": ["我当时只是提个建议", "你作为负责人没有对齐", "怎么不早点拉通风险"],
        "weakness_tactics": ["data_evidence", "firm_boundary"],
        "avatar_base": "manager_chen",
    },
    "buzzword_expert": {
        "id": "buzzword_expert",
        "name": "黑话制造机",
        "en": "The Corporate Buzzword Expert",
        "traits": ["满口赋能闭环", "回避真实指标", "过度包装"],
        "style": "高频堆砌互联网黑话，一被追问具体落地细节就开始绕圈子",
        "catchphrases": ["我们要找到核心抓手", "打通底层逻辑闭环", "拉齐业务颗粒度"],
        "weakness_tactics": ["reverse_question", "data_evidence"],
        "avatar_base": "candidate_lin",
    },
    "impossible_client": {
        "id": "impossible_client",
        "name": "奇葩霸道甲方",
        "en": "The Impossible Client",
        "traits": ["无限改稿", "极限砍价", "明天就要"],
        "style": "浮夸挑剔，边加需求边砍预算，喜欢用虚无缥缈的下一单当筹码",
        "catchphrases": ["感觉还是不够高级", "顺手改一下能花几分钟", "做好了下个大单还找你"],
        "weakness_tactics": ["firm_boundary", "witty_defuse"],
        "avatar_base": "client_gu",
    },
}


def build_custom_scenario(custom_row: Dict[str, Any]) -> Dict[str, Any]:
    """Converts a user's private custom character record into a full playable scenario config."""
    import json

    cfg = json.loads(custom_row["config_json"])
    name = custom_row["name"]
    role = custom_row["role"]
    traits: List[str] = cfg.get("personality_traits", ["画饼", "施压"])
    catchphrases: List[str] = [c.strip() for c in cfg.get("catchphrases", []) if c.strip()]
    style = cfg.get("speaking_style", "强势圆滑")
    objective_desc = cfg.get("challenge_objective", "守住职场底线，用逻辑与专业让对方心服口服")
    difficulty = cfg.get("difficulty", "normal")
    bg_map = {
        "office": "/assets/backgrounds/bg_office.jpg",
        "interview": "/assets/backgrounds/bg_interview.jpg",
        "workspace": "/assets/backgrounds/bg_workspace.jpg",
        "meeting": "/assets/backgrounds/bg_meeting.jpg",
    }
    bg_key = cfg.get("background", "office")
    template = cfg.get("appearance_template", "boss_zhou")
    if template not in ("boss_zhou", "candidate_lin", "manager_chen", "client_gu"):
        template = "boss_zhou"

    # Compute weakness tactics dynamically from chosen personality traits!
    weakness = []
    joined = " ".join(traits)
    if any(k in joined for k in ("画饼", "甩锅", "黑话", "微管理")):
        weakness.append("data_evidence")
    if any(k in joined for k in ("黑话", "微管理", "画饼")):
        weakness.append("reverse_question")
    if any(k in joined for k in ("甲方", "甩锅", "强势", "施压", "砍价")):
        weakness.append("firm_boundary")
    if not weakness:
        weakness = ["data_evidence", "firm_boundary"]

    first_phrase = catchphrases[0] if catchphrases else "这件事你先按我说的办，别那么多理由。"
    max_rounds = {"normal": 8, "hard": 7, "nightmare": 6}.get(difficulty, 8)
    target_val = {"normal": 75, "hard": 85, "nightmare": 92}.get(difficulty, 75)

    return {
        "id": f"custom:{custom_row['id']}",
        "code": "CUSTOM SCENARIO",
        "title": f"自定义对决 · {name}",
        "english_title": f"Custom Showdown: {name}",
        "tagline": f"虚构角色情景模拟：{role}（{' / '.join(traits[:3])}）",
        "is_premium": False,
        "is_custom": True,
        "custom_char_id": custom_row["id"],
        "custom_visual": cfg,
        "required_entitlement": None,
        "product_id": None,
        "difficulty_stars": {"normal": 2, "hard": 4, "nightmare": 5}.get(difficulty, 3),
        "difficulty_label": {"normal": "标准挑战", "hard": "高压进阶", "nightmare": "噩梦修罗"}.get(difficulty, "标准挑战"),
        "max_rounds": max_rounds,
        "theme_color": cfg.get("accent_color", "#EC4899"),
        "theme_secondary": "#9D174D",
        "background": bg_map.get(bg_key, "/assets/backgrounds/bg_office.jpg"),
        "bgm": "bgm_blame" if difficulty in ("hard", "nightmare") else "bgm_salary",
        "opponent": {
            "id": template,
            "name": name,
            "nickname": f"{role} · {name}",
            "role": role,
            "avatar_prefix": f"/assets/characters/{template}",
            "tags": traits[:4],
            "catchphrases": catchphrases,
            "persona_prompt": (
                f"你是玩家自定义的虚构职场对手【{name}】，职位【{role}】。性格特征：{', '.join(traits)}。"
                f"说话风格：{style}。高频口头禅：{'；'.join(catchphrases) or '按流程走'}。"
                f"请严格保持虚构娱乐与沟通演练立场，将口头禅自然融入回应。"
            ),
            "weakness_tactics": weakness,
            "resistant_tactics": ["empathy_pivot"] if "强势" in joined or "甩锅" in joined else [],
        },
        "objective": {
            "key": "custom_leverage",
            "label": "谈判胜势进度",
            "unit": "%",
            "direction": "up",
            "initial": 10,
            "target": target_val,
            "stretch": 100,
            "description": f"{objective_desc}（在 {max_rounds} 回合内将谈判胜势推升至 {target_val}% 以上或令对手完全破防）。",
        },
        "opening_sequence": [
            {
                "speaker": "system",
                "text": f"【虚构演练开场】你走进会议室，对面坐着你的自定义对手——{role}「{name}」。本对局仅用于私密沟通策略模拟。",
            },
            {
                "speaker": "opponent",
                "emotion": "confident",
                "text": f"坐吧。关于「{objective_desc}」这件事，我先定个调子——{first_phrase} 你说说看，你打算怎么配合我？",
            },
        ],
        "evidence_cards": [
            {
                "id": "ev_custom_record",
                "title": "书面沟通留痕记录",
                "tag": "客观事实",
                "summary": "整理完整的邮件、群纪要与时间线节点，打破口头模糊空间。",
                "best_tactic": "data_evidence",
                "power": 20,
                "obj_bonus": 20,
            },
            {
                "id": "ev_custom_kpi",
                "title": "量化成果与边界清单",
                "tag": "价值筹码",
                "summary": "列出你已交付的量化成果与清晰职责边界，要求对等条件。",
                "best_tactic": "firm_boundary",
                "power": 21,
                "obj_bonus": 21,
            },
            {
                "id": "ev_custom_standard",
                "title": "行业规范与替代方案",
                "tag": "专业背书",
                "summary": "拿出客观行业基准与可执行 B 方案，把选择题抛回给对方。",
                "best_tactic": "reverse_question",
                "power": 19,
                "obj_bonus": 18,
            },
            {
                "id": "ev_custom_wit",
                "title": "高情商反向拆招卡",
                "tag": "心理博弈",
                "summary": "顺着对方口头禅反推逻辑荒谬处，让对方自己陷入自相矛盾。",
                "best_tactic": "witty_defuse",
                "power": 18,
                "obj_bonus": 17,
            },
        ],
        "quick_actions": [
            {"label": "摆数据讲事实", "tactic": "data_evidence", "prompt": f"{name}，咱们直接对齐客观事实和留痕数据，您刚才的说法和实际记录存在明显出入，不如一项项核对清楚。"},
            {"label": "追问具体标准", "tactic": "reverse_question", "prompt": f"我完全愿意推进目标，但请您明确一下可量化的验收标准、资源投入和书面兑现时间表。"},
            {"label": "亮明职业底线", "tactic": "firm_boundary", "prompt": "合作建立在对等和契约之上，超出职责和合理成本的部分我无法无条件承接，这是我的可行替代方案。"},
        ],
    }


def list_builtin_scenarios() -> List[Dict[str, Any]]:
    return [BUILT_IN_SCENARIOS[k] for k in ("salary", "interview", "blame", "client")]

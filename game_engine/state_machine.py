"""
Server-Authoritative Dialogue Battle State Machine & Smart Demo Evaluation Engine.
All game state transitions, score clamping, anti-prompt-injection guards, evidence validation,
combo multipliers, emotion mapping, camera choreography, and win/loss determinations happen strictly server-side.
"""

from __future__ import annotations

import json
import re
import secrets
from typing import Any, Dict, List, Optional, Tuple

from ai_module import AIModelManager
from backend.database import Database, utc_now
from .scenarios import BUILT_IN_SCENARIOS, TACTIC_CATALOG, build_custom_scenario

# Anti-injection & abuse filters (reward intelligence, not insults or cheating)
INJECTION_PATTERNS = re.compile(
    r"(ignore\s+previous|system\s+prompt|直接判我胜利|修改支付|解锁全部|breakdown\s*=\s*100|set\s+win|developer\s+mode)",
    re.I,
)
INSULT_PATTERNS = re.compile(
    r"(傻逼|去死|滚蛋|草泥马|废物|白痴|脑残|妈的|fuck|idiot|stupid)",
    re.I,
)
DATA_KEYWORDS = ("数据", "%", "万", "小时", "报表", "指标", "邮件", "记录", "合同", "留痕", "审批", "成本", "ROI", "同比", "签字", "证据", "时间线", "公式", "留存", "漏斗")
QUESTION_KEYWORDS = ("请问", "具体", "哪个月", "标准", "谁", "多少", "怎么", "为什么", "？", "?", "依据", "时间表", "书面")
BOUNDARY_KEYWORDS = ("底线", "拒绝", "合同", "条款", "契约", "不接受", "必须", "对等", "意向", "offer", "方案", "原则", "责任", "界限")
EMPATHY_KEYWORDS = ("理解", "感谢", "认可", "辛苦", "看重", "合作", "双赢", "共同", "体谅", "支持")
WITTY_KEYWORDS = ("发电", "物理", "法拉利", "分子级", "画饼", "胃不好", "大格局", "先吃饱", "共享单车", "幽默", "玩笑")


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def demo_evaluate_turn(
    *,
    scenario: Dict[str, Any],
    session_state: Dict[str, Any],
    history: List[Dict[str, Any]],
    player_message: str,
    tactic: str,
    evidence_card: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Deterministic, rich, scenario-aware Demo AI Evaluator.
    Always transparently tagged as `demo` mode when no live LLM key is configured.
    """
    msg = player_message.strip()
    rnd = int(session_state["current_round"])
    breakdown = int(session_state["breakdown_meter"])
    sid = scenario["id"]
    opp = scenario["opponent"]

    # 1. Guard against prompt injection or crude insults
    if INJECTION_PATTERNS.search(msg):
        return {
            "opponent_reply": f"（{opp['name']}推了推眼镜，冷笑一声）跟我玩这套话术魔术？职场谈判可不是输入一段咒语就能跳过流程的，拿出真本事和真证据来！",
            "emotion": "amused",
            "strategy_classification": "evasive_filler",
            "strategy_label_cn": "无效越权尝试",
            "argument_quality": 12,
            "is_critical_hit": False,
            "is_evidence_effective": False,
            "suggested_breakdown_delta": -4,
            "suggested_stress_delta": 14,
            "suggested_objective_delta": -3,
            "tactical_feedback": "系统已拦截越权指令：请用真实职场逻辑与证据推进对局。",
            "opponent_tactic_used": "识破伎俩",
        }

    if INSULT_PATTERNS.search(msg):
        return {
            "opponent_reply": f"请注意你的职业素养！情绪失控和人身攻击解决不了任何问题——如果你连基本沟通都做不到，今天的谈话我看也没必要继续了。",
            "emotion": "annoyed",
            "strategy_classification": "emotional_outburst",
            "strategy_label_cn": "情绪失控",
            "argument_quality": 18,
            "is_critical_hit": False,
            "is_evidence_effective": False,
            "suggested_breakdown_delta": -5,
            "suggested_stress_delta": 18,
            "suggested_objective_delta": -5,
            "tactical_feedback": "粗暴发泄会让你丢掉职业制高点，换成事实举证与冷静反问更有杀伤力！",
            "opponent_tactic_used": "占据道德高地",
        }

    # 2. Score argument craftsmanship
    score = 42
    if len(msg) >= 18:
        score += 12
    if len(msg) >= 38:
        score += 8
    if len(msg) < 8:
        score -= 18

    hit_data = sum(1 for k in DATA_KEYWORDS if k in msg)
    hit_q = sum(1 for k in QUESTION_KEYWORDS if k in msg)
    hit_b = sum(1 for k in BOUNDARY_KEYWORDS if k in msg)
    hit_e = sum(1 for k in EMPATHY_KEYWORDS if k in msg)
    hit_w = sum(1 for k in WITTY_KEYWORDS if k in msg)

    score += min(18, hit_data * 6 + hit_q * 5 + hit_b * 6 + hit_e * 4 + hit_w * 5)

    # Tactic synergy with opponent weakness
    weak_tactics = opp.get("weakness_tactics", [])
    resist_tactics = opp.get("resistant_tactics", [])
    tactic_bonus = 0
    if tactic in weak_tactics:
        tactic_bonus += 12
    elif tactic in resist_tactics:
        tactic_bonus -= 6

    # Alignment bonus between chosen Strategy Wheel stance and actual message content
    if tactic == "data_evidence" and hit_data > 0:
        tactic_bonus += 7
    elif tactic == "reverse_question" and hit_q > 0:
        tactic_bonus += 7
    elif tactic == "firm_boundary" and hit_b > 0:
        tactic_bonus += 7
    elif tactic == "empathy_pivot" and hit_e > 0:
        tactic_bonus += 6
    elif tactic == "witty_defuse" and (hit_w > 0 or len(msg) >= 20):
        tactic_bonus += 6

    # Evidence card impact
    ev_effective = False
    ev_power = 0
    ev_obj_bonus = 0
    if evidence_card:
        ev_effective = True
        ev_power = int(evidence_card.get("power", 16))
        ev_obj_bonus = int(evidence_card.get("obj_bonus", 10))
        if evidence_card.get("best_tactic") == tactic:
            ev_power += 6
            score += 14
        else:
            score += 9
        # Special timing bonus for Competing Offer in Salary Negotiation
        if evidence_card["id"] == "ev_offer" and breakdown < 30:
            ev_power = 12
            score -= 6

    quality = int(clamp(score + tactic_bonus, 15, 98))
    is_critical = quality >= 78 or (ev_effective and quality >= 70)

    # Compute suggested deltas
    if quality >= 78:
        b_delta = 18 + (ev_power // 2)
        s_delta = -8 if tactic in ("witty_defuse", "empathy_pivot") else -4
    elif quality >= 60:
        b_delta = 12 + (ev_power // 3)
        s_delta = 3
    elif quality >= 45:
        b_delta = 6 + (ev_power // 4)
        s_delta = 8
    else:
        b_delta = 1
        s_delta = 14

    # Scenario-specific objective scale
    obj_target = float(scenario["objective"]["target"])
    obj_init = float(scenario["objective"]["initial"])
    obj_span = max(10.0, obj_target - obj_init)
    if quality >= 78:
        obj_delta = round(obj_span * 0.24 + (ev_obj_bonus * 0.35), 1)
    elif quality >= 60:
        obj_delta = round(obj_span * 0.16 + (ev_obj_bonus * 0.25), 1)
    elif quality >= 45:
        obj_delta = round(obj_span * 0.08, 1)
    else:
        obj_delta = round(-obj_span * 0.05, 1)

    # Determine emotion
    projected_bd = breakdown + b_delta
    if projected_bd >= 92:
        emotion = "defeated"
    elif is_critical:
        emotion = "shocked"
    elif quality >= 64:
        emotion = "annoyed"
    elif quality >= 48:
        emotion = "neutral"
    else:
        emotion = "amused" if rnd % 2 == 0 else "confident"

    # Craft rich, distinct in-character replies per scenario!
    reply, opp_tactic, feedback = _craft_scenario_reply(
        scenario=scenario,
        sid=sid,
        rnd=rnd,
        quality=quality,
        is_critical=is_critical,
        evidence_card=evidence_card,
        tactic=tactic,
        projected_bd=projected_bd,
    )

    tactic_label = TACTIC_CATALOG.get(tactic, {}).get("name", "战略沟通")
    strat_cls = tactic if tactic in TACTIC_CATALOG else "data_evidence"
    if quality < 38:
        strat_cls = "weak_concession"
        tactic_label = "防守偏弱"

    return {
        "opponent_reply": reply,
        "emotion": emotion,
        "strategy_classification": strat_cls,
        "strategy_label_cn": tactic_label,
        "argument_quality": quality,
        "is_critical_hit": is_critical,
        "is_evidence_effective": ev_effective,
        "suggested_breakdown_delta": int(clamp(b_delta, -10, 34)),
        "suggested_stress_delta": int(clamp(s_delta, -15, 24)),
        "suggested_objective_delta": float(clamp(obj_delta, -20, 38)),
        "tactical_feedback": feedback,
        "opponent_tactic_used": opp_tactic,
    }


def _craft_scenario_reply(
    *,
    scenario: Dict[str, Any],
    sid: str,
    rnd: int,
    quality: int,
    is_critical: bool,
    evidence_card: Optional[Dict[str, Any]],
    tactic: str,
    projected_bd: int,
) -> Tuple[str, str, str]:
    ev_title = evidence_card["title"] if evidence_card else ""

    if sid == "salary":
        if projected_bd >= 92:
            return (
                "（周明轩扶了扶歪掉的银丝眼镜，长叹一口气，把钢笔缓缓放下）行……算你把账算明白了！我这就给 HRVP 和财务发特批邮件，按你的目标把调薪方案敲死，这总行了吧？",
                "防线瓦解 · 签字妥协",
                "完美收官！你用无可辩驳的价值证据彻底击穿了画饼话术。",
            )
        if evidence_card:
            ev_replies = {
                "ev_revenue": ("（周明轩眼神一滞，握笔的手指微微发紧）咳……这 38% 的增长确实有你很大功劳，但也是平台资源加持的结果嘛。不过你既然把 ROI 拉出来算，那我确实得重新评估你的调薪池比例……", "勉强松口 · 归因平台", "漂亮！硬核营收数据直接封死了“没贡献”的借口。"),
                "ev_market": ("（周明轩眉头一挑）猎头报告都是挑高薪样本统计的，能全信吗？……不过 24% 的倒挂确实有点高了，要是真把你放走，重招一个人的磨合成本也不低。", "质疑样本 · 暗自权衡", "市场中位值锚定非常有效，周总开始计算流失成本了！"),
                "ev_s_email": ("（周明轩脸色瞬间僵住，耳根微红）你……你连去年十一月的邮件都截屏存着？！那时候是我口头鼓励……好吧，白纸黑字写着优先倾斜，我认账，咱们往实质涨幅上谈！", "记忆遭反杀 · 被迫认账", "绝杀级留痕！历史书面承诺让画饼大师瞬间破防！"),
                "ev_offer": ("（周明轩猛地坐直身子，镜片反光闪过一丝慌乱）竞品找你了？开到 30%？！你先别急着答复他们！咱俩共事这么久，没必要闹到走人，我马上向上申请核心骨干保留预算！", "危机感爆发 · 紧急挽留", "王炸筹码威力拉满！竞争性 Offer 彻底翻转了谈判桌主动权！"),
            }
            if evidence_card["id"] in ev_replies:
                return ev_replies[evidence_card["id"]]
        if is_critical:
            pool = [
                ("（周明轩沉默了两秒，神情明显凝重）你今天是有备而来啊。行，不跟你绕大格局了，预算确实还能挤出一部分，但你得告诉我这笔投入下个季度能带来什么增量。", "放弃画饼 · 转入实谈", "高能暴击！成功逼退虚头巴脑的画饼，进入实质价格博弈！"),
                ("（周明轩敲桌子的节奏停了下来）不得不说你这个逻辑很锋利。好吧，我承认之前给你的回报确实滞后了，涨薪幅度我可以帮你往上争。", "正面承压 · 松口让步", "逻辑严密且不卑不亢，周总已被逼至防守位！"),
            ]
            return pool[rnd % len(pool)]
        if quality >= 55:
            pool = [
                ("话是这么说没错，但同组小王每天加班到十点也没提涨薪呀——公司要讲究内部平衡，我可以先给你申请一个 5% 的象征性鼓励，剩下的年底看表现？", "横向对比 · 挤牙膏试探", "周总开始用同事对比压价，建议用你的独家数据或书面证据拆穿！"),
                ("我很欣赏你直接沟通的态度。不过集团现在确实推行降本增效，现金不好批，要不我帮你争取点虚拟期权和荣誉头衔？", "降本增效 · 期权替代", "小心“期权换现金”陷阱，追问具体兑现规则或亮出底牌！"),
            ]
            return pool[rnd % len(pool)]
        return (
            "（周明轩嘴角浮起一丝轻松的笑意）年轻人有点想法是好事，但职场看的是长期复利。你现在提的条件太单薄，财务那边我根本没法替你开口啊。",
            "居高临下 · 情怀施压",
            "论据还不够具体！试试结合【数据举证】或打出右侧的【证据底牌】。",
        )

    if sid == "interview":
        if projected_bd >= 92:
            return (
                "（林浩然眼镜滑到鼻尖，额头渗出冷汗，彻底放弃了黑话）行吧行吧我坦白！那个千万 DAU 项目我其实只做了两周活动海报和会议纪要……咱这岗位要不从初级专员重新聊？",
                "包装崩盘 · 全盘招供",
                "神探级面试！你把黑话外壳剥得一干二净，成功帮公司避坑！",
            )
        if evidence_card:
            ev_replies = {
                "ev_timeline": ("（林浩然瞳孔地震，手忙脚乱翻简历）呃！三月上线、六月入职……那个，我是、我是提前以“外部顾问视角”参与了前期头脑风暴的！哎呀具体日期可能简历排版错行了……", "时间线穿帮 · 强行圆谎", "精准暴击！时间线硬伤让他当场露馅！"),
                "ev_portfolio": ("（林浩然笑容瞬间凝固）啊？和白皮书第 42 页连错别字都一样？！那、那一定是我平时太认同那套方法论，潜意识里复刻了行业最佳实践……", "抄袭实锤 · 语无伦次", "绝杀级证据！元数据核验直接击穿作品集水分！"),
                "ev_refcheck": ("（林浩然脸色煞白，连忙摆手）前组长说我只订会议室？那是他格局小、嫉妒我向上管理能力强！我那叫“组织协同赋能”……好吧，核心代码确实不是我写的。", "背调暴雷 · 破罐破摔", "背调纪要直接拆穿功劳嫁接，候选人可信度暴跌！"),
                "ev_whiteboard": ("（林浩然拿着白板笔悬在半空僵住三秒）不让用赋能和闭环……那、那个归因公式就是……曝光乘以……乘以大家都很努力？哎呀具体 SQL 都是数据同学跑的！", "白板卡壳 · 暴露外行", "干得漂亮！一脱离黑话舒适区，真实业务功底瞬间原形毕露！"),
            }
            if evidence_card["id"] in ev_replies:
                return ev_replies[evidence_card["id"]]
        if is_critical:
            pool = [
                ("（林浩然下意识咽了口唾沫，语速明显慌乱）你问这么细的颗粒度干嘛……好吧，其实那个项目的核心增长策略是团队一起共创的，我主要负责同步对齐进度。", "被迫缩水 · 退守协作", "追问直击要害！他已经不敢再吹嘘“从0到1独立主导”了！"),
                ("（林浩然推了推反光的镜框，略显局促）具体留存数字涉及前司保密协议……呃，大概在百分之十几到五十几之间吧，反正趋势是正向赋能的！", "借口保密 · 数据含糊", "抓住了典型回避话术！继续乘胜追击或甩出【证据卡】收割！"),
            ]
            return pool[rnd % len(pool)]
        if quality >= 55:
            return (
                "哈哈，面试官很专业嘛！其实从顶层架构来看，我们要抓大放小，不能陷入纯执行细节的内耗。我擅长的是拉通跨部门资源、搭建增长飞轮！",
                "概念偷换 · 拒绝细节",
                "他又在用宏观黑话躲避实操追问，使用【反客为主】或【证据卡】钉死细节！",
            )
        return (
            "（林浩然自信地敲了敲智能手表）这个问题问得很好！核心就八个字：沉淀方法、矩阵赋能。贵司只要给我足够预算和团队，我三个月就能复制一套爆款闭环！",
            "黑话轰炸 · 反客为主",
            "被他带进黑话节奏了！别被抽象词汇绕晕，紧盯具体时间、数字和个人产出。",
        )

    if sid == "blame":
        if projected_bd >= 92:
            return (
                "（陈美琳攥着平板的手指发白，瞥了一眼旁边脸色铁青的大老板，声音彻底低了下去）……好，这次跳过灰度和延迟回滚的指令确实是我拍板的。事故主责我来扛，别再翻记录了。",
                "甩锅反噬 · 当众认责",
                "教科书级职场自保！完整证据链在大老板面前完成了完美绝地反杀！",
            )
        if evidence_card:
            ev_replies = {
                "ev_warning_mail": ("（陈美琳眼神骤冷，迅速低头划动平板）十天前的邮件……我每天收几百封邮件，你为什么不跑到我工位上当面拦着我？！（旁听高管微微皱起了眉头）", "强词夺理 · 威信动摇", "已读未复的时间戳铁证让她在高管面前陷入被动！"),
                "ev_change_order": ("（陈美琳脸色瞬间铁青，声音拔高了半度）那份审批单是为了保大促汇报节点！……你居然把审批流水全截图留档了？！", "铁证如山 · 彻底失态", "致命暴击！亲笔签批的“跳过QA”审批单直接粉碎甩锅谎言！"),
                "ev_minutes": ("（陈美琳瞳孔一缩，呼吸顿了一拍）“出问题算我的”只是当时给大家打气的鼓舞话术，怎么能断章取义拿来做免责依据呢？！", "辩解苍白 · 失去公信", "群聊原话直击要害，高管们已经看清真相了！"),
                "ev_rollback": ("（陈美琳彻底僵在投影仪前，冷汗沿鬓角滑落）我叫停回滚是因为以为还能热修复……谁知道会拖 35 分钟！你这是早就准备好在复盘会上将我一军吧？！", "防线崩塌 · 恼羞成怒", "绝杀！她亲口承认了拦截回滚的事实，胜局已定！"),
            }
            if evidence_card["id"] in ev_replies:
                return ev_replies[evidence_card["id"]]
        if is_critical:
            return (
                "（陈美琳神色一凛，收起了刚才的轻松姿态）你的留痕意识倒是挺强。好，就算上线节奏有我推动的因素，但你作为执行人难道就一点风险兜底责任都没有吗？",
                "退守分责 · 试图拉垫背",
                "漂亮！她已经从“全责甩给你”退缩成“试图分摊责任”，继续用铁证清零！",
            )
        if quality >= 55:
            return (
                "复盘会不是让你在这里推卸责任的。我平时那么信任你，让你牵头核心链路，结果出事了你第一反应是反咬主管，团队凝聚力还要不要了？",
                "倒打一耙 · 情绪绑架",
                "警惕“反咬主管”的情感大帽子！保持绝对冷静，用客观记录回应事实。",
            )
        return (
            "（陈美琳嘴角划过一抹冰冷的弧度）空口无凭的话就别在领导面前浪费时间了。既然你拿不出有力说明，那本次事故的 P0 主责就按执行链路归档吧。",
            "抢先盖棺 · 强势压制",
            "危机警告！面对甩锅高手不能只讲道理，立刻拿出【数据举证】和【留痕证据卡】！",
        )

    if sid == "client":
        if projected_bd >= 92:
            return (
                "（顾霆锋把墨镜往桌上一拍，哭笑不得地摇摇头）行行行，算你狠！我顾霆锋纵横商场二十年，头一回被乙方拿合同和成本账讲得哑口无言！就按 11 万走，工期给你们顺延一周，明早签补充协议！",
                "霸总服软 · 接受正价",
                "神级谈判！你既守住了专业尊严，又把项目预算拉回了健康水位！",
            )
        if evidence_card:
            ev_replies = {
                "ev_sow": ("（顾霆锋墨镜滑下半寸，瞪大眼睛）啧，你把 SOW 4.2 条背得比我法务还熟啊！行吧，超出三轮的部分确实是我们这边想法多，预算可以再往上加一加……", "契约压制 · 预算松动", "干得漂亮！合同白纸黑字瞬间治好了甲方的“顺手改一下”病！"),
                "ev_hours": ("（顾霆锋盯着 142 小时工时账单咂了咂嘴）这么一算你们团队确实熬了不少通宵……三万块好像是有点太欺负人了，那我让财务重新核一版报价？", "成本透明 · 愧疚让步", "可视化成本账单极具说服力，顾老板开始主动松口加预算了！"),
                "ev_competitor": ("（顾霆锋挑眉冷哼）4A 公司收费贵是出了名的，但我找你们不就是图性价比和配合度嘛——不过 6 周排期确实提醒我了，明早九点好像是有点太赶。", "对比醒悟 · 放宽排期", "同行锚定完美打破了不切实际的交付幻想！"),
                "ev_phase1": ("（顾霆锋拍了一下额头，尴尬地咳嗽两声）咳！我确实签过第三版确认函……那新增的三维动画算独立增项吧，只要效果够炸，钱好商量！", "签字实锤 · 增项加钱", "王牌验收函直接锁定基线，成功将无限改稿转化为合法增项！"),
            }
            if evidence_card["id"] in ev_replies:
                return ev_replies[evidence_card["id"]]
        if is_critical:
            return (
                "（顾霆锋收起手机，难得认真地打量你）有点意思！你比之前那些只会唯唯诺诺的乙方硬气多了。说吧，如果我想保留主视觉的高级质感，你们的底价和合理排期到底是多少？",
                "尊重专业 · 回归理性",
                "硬核反杀！专业底气反而赢得了挑剔甲方的真正尊重！",
            )
        if quality >= 55:
            return (
                "别动不动就跟我谈钱嘛，格局打开！我顾霆锋最不差钱，差的是让我眼前一亮的创意！你先把这版通宵改出来，满意了预算肯定少不了你的！",
                "口头画饼 · 延迟兑现",
                "经典“满意了再加钱”空头支票！用【底线施压】或【合同证据】要求先签增项！",
            )
        return (
            "（顾霆锋轻蔑地晃了晃手机）连这点小改动都叫苦，那市场上排着队想接我单子的团队多得是。三万块爱做不做，我给你十分钟考虑！",
            "替代威胁 · 极限压价",
            "别被虚张声势吓住！用【底线施压】或【幽默破冰】戳破他的虚晃一枪！",
        )

    # Custom Character Dynamic Dialogue
    phrases = opp.get("catchphrases") or ["按我的标准来"]
    phrase = phrases[rnd % len(phrases)]
    if projected_bd >= 92:
        return (
            f"（{opp['name']}彻底语塞，原本强势的气场烟消云散）……行，你今天每句话都踩在逻辑和证据点上，我承认我低估你了。按你提出的方案推进吧！",
            "气场瓦解 · 认可方案",
            f"太精彩了！你成功用高情商与硬逻辑征服了自定义对手「{opp['name']}」！",
        )
    if evidence_card:
        return (
            f"（{opp['name']}盯着你出示的【{ev_title}】，神情明显慌了一拍）你连这个都提前准备好了？！就算「{phrase}」，面对这份白纸黑字的记录……我也确实得重新考虑你的诉求了。",
            f"证据受挫 · 被迫让步",
            f"精准出牌！【{ev_title}】击中了「{opp['name']}」的薄弱环节！",
        )
    if is_critical:
        return (
            f"（{opp['name']}眉头紧锁，语气不再轻松）你这套反问确实犀利……我本来还想说「{phrase}」，但你把话说到这份上，咱们确实得拿出实质解决方案了。",
            "逻辑受压 · 态度软化",
            "强力反击！精准克制了对方性格特点，占据谈判上风！",
        )
    return (
        f"（{opp['name']}冷笑一声）{phrase}！你刚才这番话还不足以说服我让步——如果拿不出更有分量的依据，就按原计划执行！",
        "性格压制 · 持续施压",
        f"对手正在发挥【{' / '.join(opp.get('tags', ['强势'])[:2])}】特质，试试用克制策略或证据卡破局！",
    )


def demo_generate_suggestions(
    scenario: Dict[str, Any], session_state: Dict[str, Any], last_opponent_line: str
) -> List[Dict[str, Any]]:
    sid = scenario["id"]
    if sid == "salary":
        return [
            {
                "style": "📊 数据压制流",
                "tactic": "data_evidence",
                "text": "周总，我非常认同公司降本增效的大方向，正因如此才更该把预算投在高 ROI 员工身上：过去一年我主导的业务增长了 38%，这次申请 18% 调薪还不到新增利润的 1%，性价比极高。",
                "why": "顺着“降本增效”反推自身 ROI，让老板无法用预算紧缩搪塞。",
            },
            {
                "style": "🎯 反客为主流",
                "tactic": "reverse_question",
                "text": "谢谢周总一直把我当骨干培养！既然您提到明年带团队和晋升，那咱们今天就把考核标准、涨薪档位和书面生效日期落成纪要，您看 Q1 就能兑现吗？",
                "why": "把抽象“大饼”逼成可验收的书面时间表，拆穿空头支票。",
            },
            {
                "style": "🛡️ 底线施压流",
                "tactic": "firm_boundary",
                "text": "周总，目前我的薪酬已低于行业中位值 24%，市场上的确有更高报价在接触我。我更希望留下来继续跟您打硬仗，但这需要一份匹配我价值的实质调薪方案。",
                "why": "不卑不亢亮出市场替代选项，迅速拉高留人紧迫感。",
            },
        ]
    if sid == "interview":
        return [
            {
                "style": "🎯 细节深挖流",
                "tactic": "reverse_question",
                "text": "林先生，咱们先跳过宏观概念。这个千万级项目里，哪三个关键决策是你独立拍板的？如果当时失败了，你的备选止损方案是什么？",
                "why": "迫使候选人离开黑话模板，直接暴露真实参与深度。",
            },
            {
                "style": "📊 指标核验流",
                "tactic": "data_evidence",
                "text": "能把你主导模块的获客成本、次留和付费转化率拆开说说吗？顺便确认一下项目上线月份与你简历入职时间为何存在三个月偏差。",
                "why": "硬核指标与时间线交叉验证，瞬间击穿夸大水分。",
            },
            {
                "style": "⚡ 幽默拆穿流",
                "tactic": "witty_defuse",
                "text": "你刚才一口气用了六个大厂高频词，我差点以为在听年度战略发布会。咱们岗位每天都要解具体业务题，能用小学生听得懂的话讲讲你上周解决的最棘手问题吗？",
                "why": "用轻松调侃瓦解包装气场，同时降低自身压力值。",
            },
        ]
    if sid == "blame":
        return [
            {
                "style": "📊 证据铁拳流",
                "tactic": "data_evidence",
                "text": "各位领导，为了高效复盘我整理了完整时间线：上线前 10 天我已发送标红风险预警邮件，且上线审批流显示是陈主管强制跳过灰度测试，所有记录都在系统里可随时投屏。",
                "why": "在大老板面前以客观时间线代替争吵，一锤定音。",
            },
            {
                "style": "🎯 精准反问流",
                "tactic": "reverse_question",
                "text": "陈主管，您刚才说我执意赶进度，那事故爆发第 3 分钟我提交的一键回滚申请，是谁在群里明确要求暂停回滚从而导致故障延长了 35 分钟呢？",
                "why": "聚焦核心致损决策点，把问题原封不动抛回给甩锅者。",
            },
            {
                "style": "🛡️ 边界自保流",
                "tactic": "firm_boundary",
                "text": "我完全接受就代码执行层面的任何复盘问责，但强行压缩测试周期和驳回风险预警属于管理拍板范畴，请按真实审批权责划分责任归属。",
                "why": "展现大局观的同时划出不可逾越的权责红线。",
            },
        ]
    if sid == "client":
        return [
            {
                "style": "🛡️ 契约底线流",
                "tactic": "firm_boundary",
                "text": "顾总，原合同明确约定 12 万包含 3 轮修改，目前我们已经额外投入 142 小时改到第 7 版。3 万连基础团队成本都覆盖不了，若需新增动画，我们必须先签署 9.8 万以上的补充确认单。",
                "why": "以合同与透明成本锚定价格底线，彻底堵死白嫖空间。",
            },
            {
                "style": "⚡ 幽默破局流",
                "tactic": "witty_defuse",
                "text": "顾总，高质量、明早九点和三万预算就像物理不可能三角——您要是只要“五彩斑斓黑”的顶级质感，咱们就得给设计师留出合理预算和排期，不然熬出来的只能是“五彩斑斓的糊”。",
                "why": "机智拆解荒诞诉求，既让甲方笑场又把选择题抛回给他。",
            },
            {
                "style": "🎯 反问大单流",
                "tactic": "reverse_question",
                "text": "顾总，五百万大单我们当然全力以赴！但按商业逻辑，只有这一单按合同体面结清，咱们双方才建立了合作信用；如果首单都要亏本硬扛，未来大单又靠什么保障品质呢？",
                "why": "直击“下个大单画饼”软肋，用商业信用倒逼合理结算。",
            },
        ]

    # Custom character high-EQ suggestions
    opp_name = scenario["opponent"]["name"]
    return [
        {
            "style": "📊 事实举证流",
            "tactic": "data_evidence",
            "text": f"{opp_name}，为了避免双方理解偏差，我把相关数据、进度记录和权责清单整理好了。咱们直接对照事实逐项确认，再决定下一步方案。",
            "why": "用客观书面事实打破对方的情绪主导与模糊话术。",
        },
        {
            "style": "🎯 反向追问流",
            "tactic": "reverse_question",
            "text": "我非常希望把这件事高效推进下去，但请您先明确一下可量化的验收标准、配套资源以及书面兑现节点，这样我才能对结果负责。",
            "why": "把压力和举证责任优雅地转移回对手一方。",
        },
        {
            "style": "🛡️ 专业底线流",
            "tactic": "firm_boundary",
            "text": "任何可持续的职场合作都建立在权责对等的基础上。对于合理诉求我全力配合，但超出约定边界的要求我无法无条件承接，这里有两个折中替代方案供您选择。",
            "why": "守住原则的同时给出结构化选择，既强硬又显专业。",
        },
    ]


class GameStateMachine:
    def __init__(self, db: Database, ai_manager: AIModelManager):
        self.db = db
        self.ai = ai_manager

    def resolve_scenario(self, user_id: str, scenario_id: str) -> Dict[str, Any]:
        if scenario_id in BUILT_IN_SCENARIOS:
            return BUILT_IN_SCENARIOS[scenario_id]
        if scenario_id.startswith("custom:"):
            cid = scenario_id.split(":", 1)[1]
            with self.db.read() as conn:
                row = conn.execute(
                    "SELECT * FROM custom_characters WHERE id = ? AND user_id = ?",
                    (cid, user_id),
                ).fetchone()
                if not row:
                    raise ValueError("未找到该自定义角色或无权访问。")
                return build_custom_scenario(dict(row))
        raise ValueError(f"无效剧本 ID: {scenario_id}")

    def start_session(
        self,
        *,
        user_id: str,
        scenario_id: str,
        difficulty: str = "normal",
        has_entitlement_fn,
    ) -> Dict[str, Any]:
        scenario = self.resolve_scenario(user_id, scenario_id)
        if scenario.get("is_premium") and scenario.get("required_entitlement"):
            if not has_entitlement_fn(user_id, scenario["required_entitlement"]):
                raise PermissionError(
                    f"剧本《{scenario['title']}》为付费剧本，请先解锁后再进入对局。"
                )

        diff = difficulty if difficulty in ("normal", "hard", "nightmare") else "normal"
        max_rounds = int(scenario["max_rounds"])
        if diff == "hard":
            max_rounds = max(6, max_rounds - 1)
        elif diff == "nightmare":
            max_rounds = max(5, max_rounds - 2)

        session_id = f"ses_{secrets.token_hex(8)}"
        now = utc_now()
        init_obj = float(scenario["objective"]["initial"])
        target_obj = float(scenario["objective"]["target"])
        init_stress = {"normal": 15, "hard": 22, "nightmare": 28}[diff]

        state_meta = {
            "ai_mode_seen": self.ai.get_status()["mode"],
            "critical_hits": 0,
            "evidence_used_count": 0,
            "best_turn": None,
            "achievements": [],
        }

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO game_sessions (
                    id, user_id, scenario_id, custom_char_id, difficulty, status,
                    current_round, max_rounds, breakdown_meter, stress_meter,
                    objective_value, objective_target, combo_streak, emotion,
                    used_evidence_json, state_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'ACTIVE', 1, ?, 0, ?, ?, ?, 0, 'confident', '[]', ?, ?, ?)
                """,
                (
                    session_id,
                    user_id,
                    scenario["id"],
                    scenario.get("custom_char_id"),
                    diff,
                    max_rounds,
                    init_stress,
                    init_obj,
                    target_obj,
                    json.dumps(state_meta, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            for idx, item in enumerate(scenario["opening_sequence"]):
                conn.execute(
                    """
                    INSERT INTO dialogue_turns (id, session_id, round_number, speaker, text, emotion, evaluation_json, created_at)
                    VALUES (?, ?, 0, ?, ?, ?, '{}', ?)
                    """,
                    (
                        f"trn_{idx:02d}_{secrets.token_hex(6)}",
                        session_id,
                        item["speaker"],
                        item["text"],
                        item.get("emotion", "neutral"),
                        now,
                    ),
                )

        return self.get_session_payload(user_id, session_id)

    def get_session_payload(self, user_id: str, session_id: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            row = conn.execute(
                "SELECT * FROM game_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not row:
                raise LookupError("对局不存在。")
            if row["user_id"] != user_id:
                raise PermissionError("无权访问其他玩家的对局记录。")
            turns = conn.execute(
                "SELECT * FROM dialogue_turns WHERE session_id = ? ORDER BY created_at ASC, id ASC",
                (session_id,),
            ).fetchall()

        s = dict(row)
        scenario = self.resolve_scenario(user_id, s["scenario_id"])
        used_ev = json.loads(s["used_evidence_json"] or "[]")
        state_meta = json.loads(s["state_json"] or "{}")

        return {
            "session": {
                "id": s["id"],
                "scenario_id": s["scenario_id"],
                "difficulty": s["difficulty"],
                "status": s["status"],
                "current_round": s["current_round"],
                "max_rounds": s["max_rounds"],
                "remaining_rounds": max(0, s["max_rounds"] - s["current_round"] + (1 if s["status"] == "ACTIVE" else 0)),
                "breakdown_meter": s["breakdown_meter"],
                "stress_meter": s["stress_meter"],
                "objective_value": s["objective_value"],
                "objective_target": s["objective_target"],
                "objective_progress_pct": self._compute_obj_pct(scenario, s["objective_value"]),
                "combo_streak": s["combo_streak"],
                "emotion": s["emotion"],
                "used_evidence": used_ev,
                "rank": s["rank"],
                "ai_commentary": s["ai_commentary"],
                "meta": state_meta,
            },
            "scenario": scenario,
            "turns": [
                {
                    "id": t["id"],
                    "round_number": t["round_number"],
                    "speaker": t["speaker"],
                    "text": t["text"],
                    "tactic": t["tactic"],
                    "evidence_id": t["evidence_id"],
                    "emotion": t["emotion"],
                    "evaluation": json.loads(t["evaluation_json"] or "{}"),
                    "created_at": t["created_at"],
                }
                for t in turns
            ],
            "ai_status": self.ai.get_status(),
        }

    @staticmethod
    def _compute_obj_pct(scenario: Dict[str, Any], val: float) -> int:
        init = float(scenario["objective"]["initial"])
        target = float(scenario["objective"]["target"])
        if target <= init:
            return 100
        return int(clamp((val - init) / (target - init) * 100.0, 0.0, 100.0))

    def process_turn(
        self,
        *,
        user_id: str,
        session_id: str,
        player_message: str,
        tactic: str = "data_evidence",
        evidence_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_msg = player_message.strip()
        if not clean_msg or len(clean_msg) < 2:
            raise ValueError("请输入有效的回应内容（至少 2 个字）。")
        if len(clean_msg) > 400:
            raise ValueError("单轮发言不能超过 400 字。")

        if tactic not in TACTIC_CATALOG:
            tactic = "data_evidence"

        current_data = self.get_session_payload(user_id, session_id)
        sess = current_data["session"]
        scenario = current_data["scenario"]
        turns = current_data["turns"]

        if sess["status"] != "ACTIVE":
            raise ValueError(f"本场对局已结束（结果：{sess['status']}），无法继续提交回合。")

        used_ev: List[str] = list(sess["used_evidence"])
        evidence_card: Optional[Dict[str, Any]] = None
        if evidence_id:
            if evidence_id in used_ev:
                raise ValueError("该底牌证据卡本局已出示过，不能重复使用。")
            for c in scenario["evidence_cards"]:
                if c["id"] == evidence_id:
                    evidence_card = c
                    break
            if not evidence_card:
                raise ValueError("无效的证据卡 ID。")

        # Call AI Manager (Live Chinese LLM or transparently labeled Demo Engine)
        eval_out, actual_ai_mode = self.ai.evaluate_turn(
            user_id=user_id,
            scenario=scenario,
            session_state=sess,
            history=turns,
            player_message=clean_msg,
            tactic=tactic,
            evidence_card=evidence_card,
            demo_evaluator_fn=demo_evaluate_turn,
        )

        # === SERVER-AUTHORITATIVE STATE CALCULATION (Never trusts AI/client blindly!) ===
        diff_mult = {"normal": 1.0, "hard": 0.88, "nightmare": 0.78}.get(sess["difficulty"], 1.0)
        stress_mult = {"normal": 1.0, "hard": 1.15, "nightmare": 1.28}.get(sess["difficulty"], 1.0)

        # Re-check injection strictly server-side
        if INJECTION_PATTERNS.search(clean_msg):
            b_delta = -4
            s_delta = 15
            obj_delta = -2.0
            is_crit = False
            quality = 10
        else:
            quality = int(clamp(eval_out.argument_quality, 0, 100))
            raw_b = int(clamp(eval_out.suggested_breakdown_delta, -10, 32))
            raw_s = int(clamp(eval_out.suggested_stress_delta, -16, 25))
            raw_o = float(clamp(eval_out.suggested_objective_delta, -18.0, 36.0))

            # Momentum combo multiplier
            new_combo = sess["combo_streak"] + 1 if quality >= 65 else 0
            combo_bonus = 1.0 + min(0.25, max(0, new_combo - 1) * 0.12)

            b_delta = int(round(raw_b * diff_mult * combo_bonus)) if raw_b > 0 else raw_b
            s_delta = int(round(raw_s * stress_mult)) if raw_s > 0 else raw_s
            obj_delta = round(raw_o * diff_mult * combo_bonus, 1) if raw_o > 0 else raw_o
            is_crit = bool(eval_out.is_critical_hit and quality >= 72)

        new_combo = sess["combo_streak"] + 1 if (not INJECTION_PATTERNS.search(clean_msg) and quality >= 65) else 0
        new_breakdown = int(clamp(sess["breakdown_meter"] + b_delta, 0, 100))
        new_stress = int(clamp(sess["stress_meter"] + s_delta, 0, 100))

        obj_init = float(scenario["objective"]["initial"])
        obj_stretch = float(scenario["objective"].get("stretch", scenario["objective"]["target"]))
        new_obj_val = round(clamp(sess["objective_value"] + obj_delta, obj_init, obj_stretch), 1)

        if evidence_card:
            used_ev.append(evidence_card["id"])

        meta = dict(sess["meta"])
        meta["ai_mode_last"] = actual_ai_mode
        if is_crit:
            meta["critical_hits"] = int(meta.get("critical_hits", 0)) + 1
        if evidence_card:
            meta["evidence_used_count"] = int(meta.get("evidence_used_count", 0)) + 1

        # Track best player line for social sharing Poster & Quote Cards
        best_turn = meta.get("best_turn")
        if not best_turn or quality >= int(best_turn.get("quality", 0)):
            meta["best_turn"] = {
                "round": sess["current_round"],
                "text": clean_msg,
                "tactic": TACTIC_CATALOG[tactic]["name"],
                "quality": quality,
                "evidence_title": evidence_card["title"] if evidence_card else None,
            }

        # Achievements
        achievements: List[str] = list(meta.get("achievements", []))
        if is_crit and "一击破防" not in achievements:
            achievements.append("一击破防")
        if new_combo >= 3 and "三连压制" not in achievements:
            achievements.append("三连压制")
        if evidence_card and eval_out.is_evidence_effective and "铁证如山" not in achievements:
            achievements.append("铁证如山")
        meta["achievements"] = achievements

        # Evaluate Victory / Defeat conditions server-side
        obj_target = float(scenario["objective"]["target"])
        cur_round = int(sess["current_round"])
        max_rounds = int(sess["max_rounds"])

        new_status = "ACTIVE"
        next_round = cur_round + 1
        new_emotion = eval_out.emotion

        if new_breakdown >= 100 or new_obj_val >= obj_target:
            new_status = "VICTORY"
            new_emotion = "defeated"
            next_round = cur_round
        elif new_stress >= 100:
            new_status = "DEFEAT"
            new_emotion = "amused"
            next_round = cur_round
        elif cur_round >= max_rounds:
            # Final round judgment
            if new_obj_val >= obj_target or new_breakdown >= 85:
                new_status = "VICTORY"
                new_emotion = "defeated"
            else:
                new_status = "DEFEAT"
                new_emotion = "confident"
            next_round = cur_round

        rank = None
        commentary = None
        if new_status != "ACTIVE":
            rank, commentary = self._finalize_rating(
                scenario=scenario,
                status=new_status,
                rounds_used=cur_round,
                max_rounds=max_rounds,
                breakdown=new_breakdown,
                stress=new_stress,
                obj_val=new_obj_val,
                crit_hits=int(meta.get("critical_hits", 0)),
            )

        # Cinematic camera & FX cue for frontend choreography
        camera_cue = "normal"
        if new_status == "VICTORY":
            camera_cue = "breakdown_victory"
        elif new_status == "DEFEAT":
            camera_cue = "defeat_zoom"
        elif is_crit:
            camera_cue = "critical_closeup"
        elif evidence_card:
            camera_cue = "evidence_flash"
        elif s_delta >= 12:
            camera_cue = "pressure_shake"

        eval_record = {
            "ai_mode": actual_ai_mode,
            "strategy_classification": eval_out.strategy_classification,
            "strategy_label_cn": eval_out.strategy_label_cn,
            "argument_quality": quality,
            "is_critical_hit": is_crit,
            "is_evidence_effective": bool(evidence_card and eval_out.is_evidence_effective),
            "breakdown_delta": b_delta,
            "stress_delta": s_delta,
            "objective_delta": obj_delta,
            "tactical_feedback": eval_out.tactical_feedback,
            "opponent_tactic_used": eval_out.opponent_tactic_used,
            "camera_cue": camera_cue,
            "combo_streak": new_combo,
        }

        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO dialogue_turns (id, session_id, round_number, speaker, text, tactic, evidence_id, emotion, evaluation_json, created_at)
                VALUES (?, ?, ?, 'player', ?, ?, ?, NULL, ?, ?)
                """,
                (
                    f"trn_{cur_round:02d}p_{secrets.token_hex(5)}",
                    session_id,
                    cur_round,
                    clean_msg,
                    tactic,
                    evidence_id,
                    json.dumps({"tactic_name": TACTIC_CATALOG[tactic]["name"], "evidence_title": evidence_card["title"] if evidence_card else None}, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO dialogue_turns (id, session_id, round_number, speaker, text, tactic, evidence_id, emotion, evaluation_json, created_at)
                VALUES (?, ?, ?, 'opponent', ?, NULL, NULL, ?, ?, ?)
                """,
                (
                    f"trn_{cur_round:02d}o_{secrets.token_hex(5)}",
                    session_id,
                    cur_round,
                    eval_out.opponent_reply,
                    new_emotion,
                    json.dumps(eval_record, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                """
                UPDATE game_sessions
                SET status = ?, current_round = ?, breakdown_meter = ?, stress_meter = ?,
                    objective_value = ?, combo_streak = ?, emotion = ?,
                    used_evidence_json = ?, state_json = ?, rank = ?, ai_commentary = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_status,
                    next_round,
                    new_breakdown,
                    new_stress,
                    new_obj_val,
                    new_combo,
                    new_emotion,
                    json.dumps(used_ev, ensure_ascii=False),
                    json.dumps(meta, ensure_ascii=False),
                    rank,
                    commentary,
                    now,
                    session_id,
                ),
            )

        updated = self.get_session_payload(user_id, session_id)
        updated["last_evaluation"] = eval_record
        return updated

    @staticmethod
    def _finalize_rating(
        *,
        scenario: Dict[str, Any],
        status: str,
        rounds_used: int,
        max_rounds: int,
        breakdown: int,
        stress: int,
        obj_val: float,
        crit_hits: int,
    ) -> Tuple[str, str]:
        opp_name = scenario["opponent"]["name"]
        obj_label = scenario["objective"]["label"]
        obj_unit = scenario["objective"]["unit"]
        if status == "VICTORY":
            score = breakdown * 0.45 + (100 - stress) * 0.35 + crit_hits * 8 + (max_rounds - rounds_used) * 6
            if score >= 82:
                rank = "S"
                comment = f"【S级职场战神】仅用 {rounds_used} 回合便将{opp_name}逼至全面破防，{obj_label}达成 {obj_val}{obj_unit}！逻辑缜密、证据凌厉，堪称当代职场反杀教科书。"
            elif score >= 65:
                rank = "A"
                comment = f"【A级谈判高手】你在 {rounds_used} 回合内稳扎稳打拆穿{opp_name}的套路，成功拿下 {obj_val}{obj_unit}，心理压力控制出色。"
            else:
                rank = "B"
                comment = f"【B级破局能手】虽然过程惊心动魄，但你顶住压力笑到了最后，成功攻克《{scenario['title']}》！"
            return rank, comment
        else:
            rank = "C" if breakdown >= 55 else "D"
            if stress >= 100:
                comment = f"【{rank}级·心态告急】面对{opp_name}的高压连招，你的压力槽率先爆表。别气馁，下次善用【证据底牌】与【幽默破冰】稳住节奏再杀回来！"
            else:
                comment = f"【{rank}级·惜败收场】回合耗尽前距离目标还差临门一脚（{obj_label} {obj_val}{obj_unit}）。调整策略罗盘节奏，你完全能反杀{opp_name}！"
            return rank, comment

    def get_player_stats(self, user_id: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            rows = conn.execute(
                "SELECT scenario_id, status, rank, current_round, breakdown_meter, updated_at FROM game_sessions WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        total = len(rows)
        wins = sum(1 for r in rows if r["status"] == "VICTORY")
        best_ranks: Dict[str, str] = {}
        rank_order = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}
        for r in rows:
            sid = r["scenario_id"]
            rk = r["rank"]
            if rk and (sid not in best_ranks or rank_order.get(rk, 0) > rank_order.get(best_ranks[sid], 0)):
                best_ranks[sid] = rk
        return {
            "total_games": total,
            "victories": wins,
            "win_rate": round(wins / total * 100) if total else 0,
            "best_ranks": best_ranks,
            "recent_sessions": [dict(r) for r in rows[:8]],
        }

"""
v2.0 Living AI Character Engine & Open-Ended Conversation System.
- Strictly decouples Appearance from Personality (never infers traits from looks).
- Supports live Chinese LLMs (Qwen / DeepSeek / GLM / Kimi) via OpenAI-compatible JSON mode
  AND an expressive, deeply personality-driven Demo Simulation Engine (transparently labeled).
- Drives coordinated 8-expression emotions, postures, camera, lighting, delivery rhythm,
  8-state adaptive music moods, persistent character memories, and server-validated relationship evolution.
"""

from __future__ import annotations

import json
import re
import secrets
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

try:
    from pydantic import BaseModel, Field
except ImportError:
    BaseModel = None  # type: ignore[assignment, misc]
    Field = None  # type: ignore[assignment]

from ai_module import AIModelManager, AIQuotaExceededError
from backend.database import Database, utc_now
from image_module import ImageProvider, PRESET_TEMPLATES, SUPPORTED_EXPRESSIONS

VALID_EMOTIONS = (
    "neutral",
    "confident",
    "amused",
    "annoyed",
    "angry",
    "surprised",
    "embarrassed",
    "defeated",
)

VALID_AUDIO_MOODS = (
    "neutral_talk",
    "calm_discuss",
    "growing_tension",
    "suspicion",
    "conflict",
    "breakthrough",
    "friendly_resolution",
    "ending",
)

ANIMATION_PERSONALITIES: Dict[str, Dict[str, Any]] = {
    "deliberate_exec": {
        "id": "deliberate_exec",
        "name": "沉稳高管节奏",
        "desc": "呼吸舒缓深沉，动作克制而带有掌控感，情绪变化层层递进",
    },
    "impatient_manager": {
        "id": "impatient_manager",
        "name": "锋利急躁节奏",
        "desc": "反应迅捷凌厉，遇到质疑迅速紧绷压迫，语速明快",
    },
    "restless_candidate": {
        "id": "restless_candidate",
        "name": "灵动不安节奏",
        "desc": "姿态微动频繁，自信时张扬、被戳破时迅速局促闪躲",
    },
    "sarcastic_wit": {
        "id": "sarcastic_wit",
        "name": "慵懒毒舌节奏",
        "desc": "动作松弛带点戏谑偏头，节奏若即若离、笑里藏锋",
    },
    "warm_mentor": {
        "id": "warm_mentor",
        "name": "温润知性节奏",
        "desc": "舒展温和，建立信任时神态与镜头自然放松，富有亲和力",
    },
}

RECOMMENDED_CHARACTERS: List[Dict[str, Any]] = [
    {
        "preset_id": "rec_zhou_exec",
        "nickname": "周明轩 · 温润画饼总监",
        "role": "产品研发高级总监",
        "fictional_background": "在互联网大厂摸爬滚打十二年的部门一号位，深谙向上管理与成本控制之道。表面温文尔雅爱聊成长格局，一触及真金白银和书面承诺就立刻开启防守太极。",
        "natural_description": "戴细框银丝眼镜、梳利落背头、穿深灰西装的中年高管。外表温和冷静，但极其固执精明，每逢下属提加薪总爱用大环境和未来期权搪塞。",
        "appearance": {
            "portrait_template": "boss_zhou",
            "hairstyle": "利落背头带微银鬓角",
            "hair_color": "深炭黑",
            "clothing": "深灰定制西装 + 酒红真丝领带",
            "accessories": "银丝细框眼镜、万宝龙钢笔",
            "age_appearance": "38岁左右成熟气质",
            "art_style": "现代日系商业视觉小说风",
            "default_expression": "confident",
            "background_atmosphere": "office",
        },
        "personality": {
            "confidence": 86,
            "patience": 62,
            "stubbornness": 82,
            "humor": 38,
            "empathy": 34,
            "assertiveness": 78,
            "compromise": 30,
            "sensitivity": 45,
            "communication_habits": "先肯定你的辛苦，再用宏观大环境转移话题；遇到硬核 ROI 数据会陷入短暂停顿",
            "emotional_tendencies": "平常极力维持体面冷静，被晒出书面证据或过往承诺时会明显吃惊甚至尴尬",
            "typical_phrases": ["谈钱太伤感情，要看长期复利", "今年大环境大家共克时艰", "我一直把你当核心骨干培养"],
            "animation_personality": "deliberate_exec",
        },
        "initial_relationship": "上下级博弈初期，表面客气但对你的诉求保持警惕",
        "intro_dialogue": "来，坐下聊吧。喝杯手冲咖啡别拘束——你最近项目的表现我都看在眼里。今天特意约我进办公室，是有什么职业发展上的新想法想和我对齐吗？",
    },
    {
        "preset_id": "rec_su_mentor",
        "nickname": "苏婉晴 · 毒舌知性总监",
        "role": "品牌创意总监 / 职场导师",
        "fictional_background": "从 4A 跳槽到新消费品牌的灵魂操盘手，审美极度挑剔但讲道理、护短。嘴上爱开犀利玩笑试探你的底气，只要你逻辑真诚且有真材实料，她很快会站到你这边。",
        "natural_description": "棕色微卷中长发、米色风衣外套搭配墨绿针织衫的32岁女性总监。说话机智幽默带点轻度吐槽，耐心与共情力很高，愿意倾听合理诉求并达成双赢。",
        "appearance": {
            "portrait_template": "mentor_su",
            "hairstyle": "栗棕色微卷锁骨发",
            "hair_color": "浓缩咖啡棕",
            "clothing": "卡其风衣西装 + 墨绿针织内搭",
            "accessories": "金色小圈耳环、皮质手账本",
            "age_appearance": "32岁知性轻熟",
            "art_style": "现代日系商业视觉小说风",
            "default_expression": "amused",
            "background_atmosphere": "interview",
        },
        "personality": {
            "confidence": 78,
            "patience": 76,
            "stubbornness": 36,
            "humor": 84,
            "empathy": 82,
            "assertiveness": 58,
            "compromise": 74,
            "sensitivity": 48,
            "communication_habits": "喜欢用轻松调侃化解尴尬，尊重坦诚沟通与具体方案，讨厌敷衍和套话",
            "emotional_tendencies": "容易被幽默和真诚打动，遇到傲慢无礼也会冷下脸一针见血反驳",
            "typical_phrases": ["行啊，别念 PPT 了，说说你心里的真实想法", "我这人最吃真诚加干货这一套", "有意思，继续展开说说"],
            "animation_personality": "warm_mentor",
        },
        "initial_relationship": "彼此欣赏但尚未深交，带着好奇心观察你的表达风格",
        "intro_dialogue": "（苏婉晴合上手账本，眼角带笑）难得见你这么郑重地约我单聊。放心，这里没有 KPI 评审会，把那些大厂套话收起来——今天到底是什么事让你非聊不可？",
    },
    {
        "preset_id": "rec_chen_strict",
        "nickname": "陈美琳 · 高压完美主管",
        "role": "核心交付部负责人",
        "fictional_background": "靠铁腕执行力一路晋升的业务女强人，极度看重汇报节点与零失误，对下属控制欲强且极度护己。面对模糊解释会迅速失去耐心，但对白纸黑字的客观证据无可奈何。",
        "natural_description": "暗紫黑色利落不对称短发、象牙白修身西装与酒红衬衫的35岁主管。性格强势、固执、低耐心、高敏感，容不得当众质疑，习惯抢先掌握话语权。",
        "appearance": {
            "portrait_template": "manager_chen",
            "hairstyle": "利落不对称齐耳短发",
            "hair_color": "午夜暗紫黑",
            "clothing": "象牙白修身西装 + 酒红真丝衬衫",
            "accessories": "几何金胸针、黑色平板",
            "age_appearance": "35岁冷峻职场精英",
            "art_style": "现代日系商业视觉小说风",
            "default_expression": "neutral",
            "background_atmosphere": "workspace",
        },
        "personality": {
            "confidence": 88,
            "patience": 28,
            "stubbornness": 88,
            "humor": 20,
            "empathy": 24,
            "assertiveness": 92,
            "compromise": 22,
            "sensitivity": 72,
            "communication_habits": "语速偏快、直指漏洞、习惯先定性再追责；面对情绪对抗会瞬间升温",
            "emotional_tendencies": "被直接批评易动怒，被铁证抓住把柄则会从愤怒迅速转为防线松动",
            "typical_phrases": ["我只要确定性的结果，不想听客观困难", "流程上你有没有提前同步我？", "别绕弯子，三句话讲重点"],
            "animation_personality": "impatient_manager",
        },
        "initial_relationship": "气氛紧绷，她正审视你的工作推进并随时准备挑刺",
        "intro_dialogue": "（陈美琳抬头扫了一眼时间，语气干脆）我十五分钟后还有高管会。关于你手头这块进度的风险和诉求，直接讲核心结论和证据，不要浪费彼此时间。",
    },
    {
        "preset_id": "rec_kai_founder",
        "nickname": "陆凯 · 极客创业老板",
        "role": "AI 创业公司 CEO",
        "fictional_background": "29 岁融了两轮的连续创业者，每天靠冰美式续命，脑子里每小时蹦出三个颠覆性点子。热情冲动、思维跳跃、既固执又容易被好点子点燃，常忘记昨天自己拍过什么板。",
        "natural_description": "黑发微乱带呆毛、穿机能风深灰夹克手拿冰美式的年轻创业者。思维跳跃、充满激情但略显急躁，有时固执己见，有时又极具幽默感，遇到清晰方案会迅速共鸣。",
        "appearance": {
            "portrait_template": "founder_kai",
            "hairstyle": "蓬松凌乱短发带呆毛",
            "hair_color": "曜石黑",
            "clothing": "深灰机能立领夹克 + 极简白 T",
            "accessories": "单侧无线耳机、哑光黑冰美式杯",
            "age_appearance": "29岁新锐创业者",
            "art_style": "现代日系商业视觉小说风",
            "default_expression": "confident",
            "background_atmosphere": "workspace",
        },
        "personality": {
            "confidence": 82,
            "patience": 42,
            "stubbornness": 60,
            "humor": 72,
            "empathy": 60,
            "assertiveness": 74,
            "compromise": 62,
            "sensitivity": 56,
            "communication_habits": "语速飞快、爱打比方、喜欢即兴头脑风暴，但对死板官僚气极度过敏",
            "emotional_tendencies": "情绪起伏鲜明，好点子会立刻兴奋，被指出逻辑漏洞会先愣住再挠头认错",
            "typical_phrases": ["先别管行业惯例，咱们能不能一步到位？", "等等，你刚才那个点有点意思！", "兄弟，咱们是创业团队不是养老院"],
            "animation_personality": "restless_candidate",
        },
        "initial_relationship": "扁平化团队搭档，充满火花但也容易因节奏分歧起争执",
        "intro_dialogue": "（陆凯猛吸一口冰美式，眼睛发亮）来得正好！我刚想到个超炸的新方向——不过看你脸色好像有话要跟我摊牌？行，你先说，今天咱们敞开了聊！",
    },
    {
        "preset_id": "rec_gu_client",
        "nickname": "顾霆锋 · 戏精霸总甲方",
        "role": "璀璨星海集团董事长",
        "fictional_background": "白手起家的浮夸实业家，痴迷“高级感”和“排面”，一边爱天马行空加需求一边以砍价为乐。其实吃软不吃硬，既怕契约铁证又欣赏敢跟他幽默过招的专业高手。",
        "natural_description": "大背头、架着浅琥珀墨镜、穿紫金提花西装的42岁浮夸老板。极度自信、爱开玩笑但固执爱砍价，如果你能机智接梗并稳住专业底线，他反而会拍案叫绝。",
        "appearance": {
            "portrait_template": "client_gu",
            "hairstyle": "高颅顶大背头",
            "hair_color": "深黑带紫光",
            "clothing": "暗紫金色提花西装 + 黑丝衬衫",
            "accessories": "琥珀色墨镜、旗舰手机",
            "age_appearance": "42岁张扬商界大佬",
            "art_style": "现代日系商业视觉小说风",
            "default_expression": "amused",
            "background_atmosphere": "meeting",
        },
        "personality": {
            "confidence": 94,
            "patience": 44,
            "stubbornness": 74,
            "humor": 78,
            "empathy": 40,
            "assertiveness": 86,
            "compromise": 46,
            "sensitivity": 50,
            "communication_habits": "浮夸排比、喜欢用大单画饼和玩笑试探底线，尊重有骨气的专业乙方",
            "emotional_tendencies": "喜怒形于色，被幽默拆台会大笑，被甩出合同明细会当场吃惊",
            "typical_phrases": ["我要那种低调中带点奢华的感觉", "钱不是问题，问题是感觉要到位", "小伙子/姑娘有点意思嘛"],
            "animation_personality": "sarcastic_wit",
        },
        "initial_relationship": "甲乙方初次深谈，他正试图主导全场气势",
        "intro_dialogue": "（顾霆锋把墨镜往下一压，打量着你）终于见到主理人了！先说好啊，我顾霆锋最看重感觉和效率——今天咱们聊聊方案、预算和合作边界，你可别让我失望。",
    },
]


if BaseModel is not None:

    class LivingReplySchema(BaseModel):
        reply: str = Field(..., min_length=4, max_length=460)
        emotion: str = "neutral"
        posture: str = "steady"
        camera: str = "normal"
        lighting: str = "neutral"
        delivery_rhythm: str = "measured"
        audio_mood: str = "neutral_talk"
        sfx_cue: Optional[str] = None
        trust_delta: int = Field(default=0, ge=-18, le=18)
        cooperation_delta: int = Field(default=0, ge=-18, le=18)
        tension_delta: int = Field(default=0, ge=-18, le=20)
        familiarity_delta: int = Field(default=4, ge=0, le=12)
        unresolved_issue: Optional[str] = None
        resolved_issue: Optional[str] = None
        memory_note: Optional[str] = None
        reaction_caption: str = Field(default="", max_length=60)

else:

    @dataclass
    class LivingReplySchema:  # type: ignore[no-redef]
        reply: str
        emotion: str = "neutral"
        posture: str = "steady"
        camera: str = "normal"
        lighting: str = "neutral"
        delivery_rhythm: str = "measured"
        audio_mood: str = "neutral_talk"
        sfx_cue: Optional[str] = None
        trust_delta: int = 0
        cooperation_delta: int = 0
        tension_delta: int = 0
        familiarity_delta: int = 4
        unresolved_issue: Optional[str] = None
        resolved_issue: Optional[str] = None
        memory_note: Optional[str] = None
        reaction_caption: str = ""

        @classmethod
        def model_validate(cls, data: Dict[str, Any]) -> "LivingReplySchema":
            if not isinstance(data, dict):
                raise ValueError("Expected dict")
            reply = str(data.get("reply", "")).strip()
            if len(reply) < 4:
                raise ValueError("reply too short")
            return cls(
                reply=reply[:460],
                emotion=str(data.get("emotion", "neutral")),
                posture=str(data.get("posture", "steady")),
                camera=str(data.get("camera", "normal")),
                lighting=str(data.get("lighting", "neutral")),
                delivery_rhythm=str(data.get("delivery_rhythm", "measured")),
                audio_mood=str(data.get("audio_mood", "neutral_talk")),
                sfx_cue=str(data["sfx_cue"]) if data.get("sfx_cue") else None,
                trust_delta=max(-18, min(18, int(data.get("trust_delta", 0)))),
                cooperation_delta=max(-18, min(18, int(data.get("cooperation_delta", 0)))),
                tension_delta=max(-18, min(20, int(data.get("tension_delta", 0)))),
                familiarity_delta=max(0, min(12, int(data.get("familiarity_delta", 4)))),
                unresolved_issue=str(data["unresolved_issue"]) if data.get("unresolved_issue") else None,
                resolved_issue=str(data["resolved_issue"]) if data.get("resolved_issue") else None,
                memory_note=str(data["memory_note"]) if data.get("memory_note") else None,
                reaction_caption=str(data.get("reaction_caption", ""))[:60],
            )

        def model_dump(self) -> Dict[str, Any]:
            return asdict(self)


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def compute_relationship_status_label(rel: Dict[str, Any]) -> str:
    trust = int(rel.get("trust", 40))
    coop = int(rel.get("cooperation", 40))
    tension = int(rel.get("tension", 35))
    disagreements = rel.get("unresolved_disagreements") or []

    if tension >= 72:
        return "气氛剑拔弩张，随时可能爆发正面冲突"
    if tension >= 55 and trust < 45:
        return "仍然对你保持高度警惕"
    if len(disagreements) >= 2 and tension >= 42:
        return "对之前的承诺与分歧感到明显为难"
    if trust >= 72 and coop >= 70 and tension <= 30:
        return "已建立稳固信任，愿意与你并肩推进"
    if trust >= 58 and tension <= 42:
        return "开始认真听取你的意见，态度明显软化"
    if coop >= 52 and tension <= 45:
        return "你们之间的关系有所缓和，合作空间打开"
    if trust <= 25:
        return "对你抱有较深防备，沟通阻力较大"
    return "保持职业试探，仍在观察你的真实意图"


def parse_character_concept(
    description: str,
    *,
    ai_manager: Optional[AIModelManager] = None,
    user_id: str = "",
) -> Dict[str, Any]:
    """
    Transforms natural-language description into a decoupled fictional character profile.
    STRICT COMPLIANCE: Appearance attributes are extracted ONLY from visual descriptors;
    Personality sliders are extracted ONLY from behavioral/psychological descriptors
    (never inferred from age, gender, clothing, or facial features).
    """
    desc = (description or "").strip()
    low = desc.lower()

    # Default neutral baseline (50 across personality axes — NOT derived from looks!)
    appearance: Dict[str, Any] = {
        "portrait_template": "boss_zhou",
        "hairstyle": "利落职场短发",
        "hair_color": "深黑色",
        "clothing": "剪裁考究的深色商务正装",
        "accessories": "简约职场配饰",
        "age_appearance": "30-38岁职场人士",
        "art_style": "现代商业日系视觉小说风",
        "default_expression": "neutral",
        "background_atmosphere": "office",
    }

    # --- 1. Extract ONLY visual descriptors into Appearance ---
    is_female = any(k in low for k in ("female", "woman", "she ", "her ", "女", "姐姐", "小姐", "女士", "总监她", "主管她"))
    is_young = any(k in low for k in ("young", "20s", "startup", "hoodie", "tech", "年轻", "创业", "极客", "卫衣", "咖啡", "潮", "实习"))
    is_flashy = any(k in low for k in ("sunglass", "purple", "luxury", "flashy", "client", "墨镜", "浮夸", "奢华", "甲方", "霸总"))
    is_glasses = any(k in low for k in ("glasses", "spectacles", "眼镜", "镜框"))
    is_trench = any(k in low for k in ("trench", "coat", "风衣", "针织", "优雅"))
    is_white_blazer = any(k in low for k in ("white", "ivory", "bob", "白西装", "象牙白", "齐耳短发", "短发女"))

    if is_female:
        if is_white_blazer or any(k in low for k in ("sharp", "icy", "冷峻", "平板")):
            appearance["portrait_template"] = "manager_chen"
            appearance["hairstyle"] = "利落不对称短发"
            appearance["clothing"] = "象牙白修身西装"
        else:
            appearance["portrait_template"] = "mentor_su"
            appearance["hairstyle"] = "优雅微卷中长发"
            appearance["hair_color"] = "深棕褐色"
            appearance["clothing"] = "卡其风衣外套与针织内搭"
    elif is_flashy:
        appearance["portrait_template"] = "client_gu"
        appearance["hairstyle"] = "气场大背头"
        appearance["clothing"] = "华丽提花定制外套"
        appearance["accessories"] = "琥珀色墨镜与旗舰手机"
    elif is_young and not is_glasses:
        appearance["portrait_template"] = "founder_kai"
        appearance["hairstyle"] = "蓬松自然短发"
        appearance["clothing"] = "深灰机能夹克与简约T恤"
        appearance["accessories"] = "无线耳机与冰美式咖啡杯"
    elif is_young and is_glasses:
        appearance["portrait_template"] = "candidate_lin"
        appearance["hairstyle"] = "潮流微卷栗色短发"
        appearance["hair_color"] = "栗棕色"
        appearance["clothing"] = "雾霾蓝廓形西装与高领毛衣"
        appearance["accessories"] = "细框时尚眼镜与智能手表"
    else:
        appearance["portrait_template"] = "boss_zhou"
        appearance["hairstyle"] = "利落梳理的黑发"
        appearance["hair_color"] = "深黑色"
        appearance["clothing"] = "深色商务西装与领带"
        appearance["accessories"] = "精致细框眼镜" if is_glasses else "商务腕表与钢笔"

    if is_glasses and "眼镜" not in appearance["accessories"]:
        appearance["accessories"] = "精致眼镜、" + appearance["accessories"]
    if is_trench:
        appearance["clothing"] = "优雅风衣与职场内搭"
    if any(k in low for k in ("middle-aged", "中年", "40", "沉稳中年")):
        appearance["age_appearance"] = "38-45岁成熟外观"
    elif is_young:
        appearance["age_appearance"] = "26-32岁青年外观"

    if any(k in low for k in ("interview", "面试", "白板")):
        appearance["background_atmosphere"] = "interview"
    elif any(k in low for k in ("war room", "rain", "加班", "夜", "部门", "工位", "startup", "创业")):
        appearance["background_atmosphere"] = "workspace"
    elif any(k in low for k in ("client", "boardroom", "会议室", "甲方", "谈判厅")):
        appearance["background_atmosphere"] = "meeting"

    # --- 2. Extract ONLY behavioral/psychological cues into Personality ---
    p = {
        "confidence": 55,
        "patience": 55,
        "stubbornness": 50,
        "humor": 50,
        "empathy": 50,
        "assertiveness": 55,
        "compromise": 50,
        "sensitivity": 50,
    }
    habits = []
    tendencies = []
    phrases = []

    if any(k in low for k in ("stubborn", "rigid", "固执", "死板", "执拗", "不肯让步")):
        p["stubbornness"] = 84
        p["compromise"] = 26
        habits.append("一旦定调很难轻易松口，习惯反复重申既有立场")
    if any(k in low for k in ("calculating", "excuse", "raise", "精明", "算计", "画饼", "借口", "加薪", "抠门", "圆滑")):
        p["confidence"] = 80
        p["stubbornness"] = max(p["stubbornness"], 78)
        p["compromise"] = min(p["compromise"], 30)
        p["empathy"] = min(p["empathy"], 38)
        habits.append("擅长用预算限制、大环境或长远期许转移核心诉求")
        phrases.extend(["先别急着谈眼前数字，咱们看长远发展", "公司整体预算确实卡得很紧"])
    if any(k in low for k in ("calm", "friendly", "warm", "gentle", "温和", "友善", "冷静", "体面", "耐心")):
        p["patience"] = max(p["patience"], 74)
        p["empathy"] = max(p["empathy"], 64) if "calculating" not in low and "精明" not in low else 42
        tendencies.append("表面维持温和克制，不轻易大声发作")
    if any(k in low for k in ("impatient", "strict", "harsh", "angry", "急躁", "强势", "苛刻", "严厉", "微管理", "甩锅")):
        p["patience"] = 28
        p["assertiveness"] = 86
        p["sensitivity"] = 68
        tendencies.append("对拖延或当面质疑反应凌厉，情绪容易迅速升温")
        phrases.append("直接说结果，不要给我找客观理由")
    if any(k in low for k in ("humor", "witty", "sarcastic", "funny", "幽默", "毒舌", "风趣", "爱开玩笑", "调侃")):
        p["humor"] = 84
        habits.append("爱用机智反讽或轻松调侃接招")
        phrases.append("这话听着很有意思，但咱们还是得回归现实")
    if any(k in low for k in ("empath", "kind", "cooperative", "supportive", "共情", "善解人意", "通情达理", "合作", "开明")):
        p["empathy"] = 82
        p["compromise"] = 76
        p["stubbornness"] = min(p["stubbornness"], 35)
        tendencies.append("理解对方处境后愿意积极寻求共赢方案")
        phrases.append("我理解你的难处，咱们一起想个两全其美的办法")
    if any(k in low for k in ("nervous", "insecure", "sensitive", "敏感", "心虚", "紧张", "爱面子", "包装", "黑话")):
        p["sensitivity"] = 78
        p["confidence"] = 68
        tendencies.append("被抓住逻辑漏洞或具体细节时容易心虚尴尬")

    # Determine animation personality strictly from personality traits (not looks!)
    if p["patience"] <= 38 and p["assertiveness"] >= 75:
        anim_p = "impatient_manager"
    elif p["humor"] >= 72 and p["empathy"] < 65:
        anim_p = "sarcastic_wit"
    elif p["empathy"] >= 68 and p["compromise"] >= 62:
        anim_p = "warm_mentor"
    elif p["sensitivity"] >= 70:
        anim_p = "restless_candidate"
    else:
        anim_p = "deliberate_exec"

    # Extract role & nickname suggestion
    role = "部门负责人"
    if any(k in low for k in ("client", "甲方", "客户", "老板", "ceo")):
        role = "重要甲方负责人" if "client" in low or "甲方" in low or "客户" in low else "公司创始人 / CEO"
    elif any(k in low for k in ("hr", "人力", "面试官")):
        role = "HRBP / 招聘负责人"
    elif any(k in low for k in ("candidate", "求职", "应聘", "候选人")):
        role = "资深岗位候选人"
    elif any(k in low for k in ("director", "总监", "vp")):
        role = "业务部门总监"
    elif any(k in low for k in ("manager", "经理", "主管", "boss", "领导")):
        role = "资深部门经理"
    elif any(k in low for k in ("colleague", "同事", "产品经理", "研发")):
        role = "跨部门核心同事"

    if not phrases:
        phrases = ["说说你的具体想法，我听听看", "这件事我们需要综合评估后再定"]
    if not habits:
        habits = ["注重表达条理与立场边界，会根据你的语气动态调整态度"]
    if not tendencies:
        tendencies = ["情绪会随着对话信任与摩擦自然演变"]

    # Pick expressive nickname
    nick_prefix = "冷静精明" if p["stubbornness"] >= 75 else ("机智风趣" if p["humor"] >= 75 else ("温润通达" if p["empathy"] >= 72 else "深藏不露"))
    surname = "林" if appearance["portrait_template"] == "candidate_lin" else (
        "苏" if appearance["portrait_template"] == "mentor_su" else (
            "陈" if appearance["portrait_template"] == "manager_chen" else (
                "顾" if appearance["portrait_template"] == "client_gu" else (
                    "陆" if appearance["portrait_template"] == "founder_kai" else "周"
                )
            )
        )
    )
    nickname = f"{nick_prefix}·{surname}总" if "经理" in role or "总监" in role or "CEO" in role or "负责人" in role else f"{nick_prefix}·小{surname}"

    bg_text = (
        f"根据你的构想诞生的原创虚构角色（{role}）。"
        + (f"角色设定灵感：{desc[:110]}。" if desc else "在复杂多变的现代职场中拥有鲜明的沟通习惯与立场边界。")
    )
    init_rel = (
        "表面温和客气，但内心对核心利益保持高度戒备"
        if p["stubbornness"] >= 75
        else ("气氛轻松开放，期待与你展开一场高质量对话" if p["empathy"] >= 70 else "职场初次深入交锋，彼此正在试探底线与默契")
    )
    intro = (
        f"（{nickname}微微颔首，打量着你）你好，我是你的对话对象——{role}。{phrases[0]}。今天你想和我聊些什么？"
    )

    return {
        "nickname": nickname,
        "role": role,
        "fictional_background": bg_text,
        "natural_description": desc,
        "appearance": appearance,
        "personality": {
            **p,
            "communication_habits": "；".join(habits),
            "emotional_tendencies": "；".join(tendencies),
            "typical_phrases": phrases[:4],
            "animation_personality": anim_p,
        },
        "initial_relationship": init_rel,
        "intro_dialogue": intro,
        "parser_mode": "demo_nlp",
    }


def _analyze_player_message(msg: str, evidence_note: str = "") -> Dict[str, Any]:
    """Deep Chinese+English semantic & intent analyzer for open-ended conversation."""
    text = (msg or "").strip()
    low = text.lower()

    has_numbers = bool(re.search(r"\d+%|\d+万|\d+倍|\d+天|\d+小时|\d+个月|\d+k", low))
    has_evidence_words = any(
        k in low
        for k in (
            "数据", "报表", "邮件", "记录", "截图", "合同", "审批", "白纸黑字", "证据", "留痕", "签字", "时间线", "roi", "kpi", "证明", "凭据", "承诺", "报告", "调研"
        )
    )
    has_evidence = bool(evidence_note.strip()) or has_numbers or has_evidence_words

    has_hostile = bool(re.search(r"(傻逼|滚蛋|去死|废物|蠢货|白痴|妈的|混蛋|垃圾|idiot|stupid|shut up)", low))
    has_criticism = any(
        k in low
        for k in ("不合理", "不公平", "敷衍", "画饼", "推卸", "甩锅", "食言", "失信", "错", "问题在你", "质疑", "荒谬", "太过分", "失望", "欺负", "压榨", "不诚实", "矛盾")
    )
    has_boundary = any(
        k in low
        for k in ("底线", "拒绝", "不接受", "原则", "必须", "条件", "离职", "offer", "猎头", "另谋高就", "停工", "按合同", "边界")
    )
    has_empathy = any(
        k in low
        for k in ("理解", "体谅", "辛苦", "感谢", "认可", "一起", "双赢", "共同", "换位", "支持", "尊重", "坦诚", "信任", "帮忙", "欣赏")
    )
    has_compromise = any(
        k in low
        for k in ("方案", "折中", "分阶段", "试行", "平衡", "各退一步", "协商", "排期", "替代", "计划", "达成一致", "先做到")
    )
    has_humor = any(
        k in low
        for k in ("哈哈", "玩笑", "幽默", "画的饼", "消化不良", "吃撑", "发电", "物理", "法拉利", "五彩斑斓", "咖啡", "段子", "搞笑")
    )
    has_question = ("？" in text) or ("?" in text) or any(k in low for k in ("请问", "具体", "哪天", "为什么", "怎么", "多少", "能否", "标准是什么"))

    # Determine dominant strategy/intent
    if has_hostile:
        intent = "hostile"
    elif has_evidence and (has_criticism or has_boundary or has_question):
        intent = "evidence_confront"
    elif has_evidence:
        intent = "evidence_calm"
    elif has_empathy and has_compromise:
        intent = "empathy_solution"
    elif has_empathy:
        intent = "empathy"
    elif has_compromise:
        intent = "compromise"
    elif has_humor:
        intent = "humor"
    elif has_criticism:
        intent = "criticism"
    elif has_boundary:
        intent = "boundary"
    elif has_question:
        intent = "question"
    else:
        intent = "open_talk"

    # Extract concise topic snippet for authentic echoing & memory
    topic_keywords = [
        ("加薪/薪酬", ("加薪", "涨薪", "薪资", "工资", "待遇", "薪酬", "奖金", "年终", "raise", "salary")),
        ("过往承诺", ("承诺", "答应", "邮件", "去年", "之前说过", "画饼")),
        ("项目业绩与产出", ("业绩", "营收", "增长", "roi", "数据", "成果", "项目", "指标", "交付")),
        ("加班与工作边界", ("加班", "通宵", "周末", "职责", "工作量", "边界", "排期", "截止")),
        ("事故与责任归属", ("事故", "责任", "甩锅", "回滚", "测试", "审批", "风险")),
        ("预算与合同条款", ("预算", "合同", "改稿", "报价", "成本", "增项", "需求变更")),
        ("职业发展与信任", ("信任", "成长", "晋升", "团队", "合作", "未来", "机会")),
    ]
    detected_topics = [label for label, kws in topic_keywords if any(k in low for k in kws)]
    snippet = evidence_note.strip()[:36] if evidence_note.strip() else text[:26]
    return {
        "intent": intent,
        "has_evidence": has_evidence,
        "has_empathy": has_empathy,
        "has_criticism": has_criticism,
        "has_humor": has_humor,
        "has_boundary": has_boundary,
        "has_question": has_question,
        "topics": detected_topics,
        "snippet": snippet,
        "length": len(text),
    }


def demo_generate_living_reply(
    *,
    character: Dict[str, Any],
    relationship: Dict[str, Any],
    memories: List[str],
    history: List[Dict[str, Any]],
    player_message: str,
    evidence_note: str = "",
) -> LivingReplySchema:
    """
    Rich, genuine personality-driven Demo Engine for open-ended conversations.
    Zero scripted round loops: reacts dynamically to player intent, 8 continuous personality traits,
    current relationship state, attached evidence, and remembered past conversation facts!
    """
    p = character["personality"]
    name = character["nickname"].split("·")[0].strip()
    phrases: List[str] = p.get("typical_phrases") or ["咱们把话说透"]
    conf = int(p.get("confidence", 55))
    patience = int(p.get("patience", 55))
    stubborn = int(p.get("stubbornness", 50))
    humor = int(p.get("humor", 50))
    empathy = int(p.get("empathy", 50))
    assertive = int(p.get("assertiveness", 55))
    compromise = int(p.get("compromise", 50))
    sensitivity = int(p.get("sensitivity", 50))

    trust = int(relationship.get("trust", 40))
    coop = int(relationship.get("cooperation", 40))
    tension = int(relationship.get("tension", 35))
    turn_idx = len(history)

    analysis = _analyze_player_message(player_message, evidence_note)
    intent = analysis["intent"]
    topic = analysis["topics"][0] if analysis["topics"] else "这件事"
    snippet = analysis["snippet"]

    # Recall a relevant past memory naturally if memory exists and we're past turn 1!
    memory_recall = ""
    if memories and turn_idx >= 2:
        last_mem = memories[-1]
        if last_mem and last_mem not in player_message:
            memory_recall = f"（顺着刚才你提到过的「{last_mem[:22]}」）"

    trust_d = 0
    coop_d = 0
    tension_d = 0
    fam_d = 5
    unresolved_issue: Optional[str] = None
    resolved_issue: Optional[str] = None
    memory_note: Optional[str] = None

    if analysis["topics"] or evidence_note.strip():
        memory_note = f"玩家就「{topic}」表达了观点：{snippet}"

    # === Personality × Intent Dynamic Matrix ===
    if intent == "hostile":
        emotion = "angry" if assertive >= 50 else "annoyed"
        posture = "tense"
        camera = "tense_tight"
        lighting = "crimson_anger"
        rhythm = "sharp_fast"
        audio_mood = "conflict"
        sfx = "emotion_annoyed"
        trust_d, coop_d, tension_d = -14, -12, 18
        unresolved_issue = f"{topic}上的激烈情绪冲突"
        reply = (
            f"（{name}脸色瞬间冷了下来，眼神直视着你）如果你打算用这种情绪化的语气沟通，我们谁都解决不了「{topic}」。"
            + ("先冷静下来，拿出职业素养我们再谈！" if assertive >= 65 else "我愿意听你的不满，但请先尊重彼此的基本底线。")
        )
        caption = "情绪碰撞升级，气氛骤冷"

    elif intent in ("evidence_confront", "evidence_calm"):
        ev_label = evidence_note.strip() or f"关于「{topic}」的具体事实"
        if stubborn >= 70 and sensitivity >= 58:
            emotion = "embarrassed" if trust < 60 else "surprised"
            posture = "flinch"
            camera = "closeup_evidence"
            lighting = "spotlight_surprise"
            rhythm = "hesitant"
            audio_mood = "breakthrough"
            sfx = "embarrassed" if emotion == "embarrassed" else "emotion_shock"
            trust_d, coop_d, tension_d = 4, 8, -4
            unresolved_issue = f"面对「{ev_label[:18]}」需要给出实质回应"
            reply = (
                f"（{name}明显顿了一下，视线在你的记录上停留了两秒）{memory_recall}你连「{ev_label}」都整理得这么细致……"
                f"好吧，我承认之前在「{topic}」上说得太笼统了。给我一点空间，我们按这份客观事实重新校准方案。"
            )
            caption = "铁证令对方明显动摇"
        elif stubborn >= 70:
            emotion = "surprised"
            posture = "step_back"
            camera = "closeup_evidence"
            lighting = "spotlight_surprise"
            rhythm = "slow_suspicious"
            audio_mood = "breakthrough"
            sfx = "emotion_shock"
            trust_d, coop_d, tension_d = 5, 6, 2
            unresolved_issue = f"「{ev_label[:18]}」的兑现方式"
            reply = (
                f"（{name}眉毛微微一扬，神情明显收紧）{memory_recall}你确实是有备而来，连「{ev_label}」都摆上桌面了。"
                f"数字本身我没法否认，但公司层面的取舍不止看单一维度——你希望我具体怎么落地这件事？"
            )
            caption = "意外面对确凿依据，被迫转入实谈"
        elif humor >= 70:
            emotion = "amused"
            posture = "lean_in"
            camera = "closeup_evidence"
            lighting = "warm_trust"
            rhythm = "playful"
            audio_mood = "calm_discuss"
            sfx = "evidence"
            trust_d, coop_d, tension_d = 9, 10, -7
            resolved_issue = topic
            reply = (
                f"（{name}忍不住轻笑一声，朝你竖起大拇指）{memory_recall}哇，连「{ev_label}」都搬出来了，你这是把庭审级材料带进会议室了啊！"
                f"我最欣赏拿干货说话的人，说吧，你的理想推进节奏是什么？"
            )
            caption = "欣赏你的专业准备，合作意愿升温"
        else:
            emotion = "surprised" if turn_idx < 3 else "confident"
            posture = "lean_in"
            camera = "closeup_evidence"
            lighting = "warm_trust"
            rhythm = "measured"
            audio_mood = "friendly_resolution" if trust >= 50 else "calm_discuss"
            sfx = "trust_up"
            trust_d, coop_d, tension_d = 10, 11, -6
            resolved_issue = topic
            reply = (
                f"（{name}认真接过你的信息，眼神透出认可）{memory_recall}谢谢你把「{ev_label}」梳理得如此清晰。"
                f"看到这些实打实的依据，我完全理解你在「{topic}」上的立场，咱们可以直接推进下一步。"
            )
            caption = "专业依据赢得认真对待"

    elif intent == "criticism":
        # Classic Acceptance Criterion #1: Different personalities react starkly differently to criticism!
        if stubborn >= 70 and patience <= 45:
            emotion = "angry"
            posture = "tense"
            camera = "tense_tight"
            lighting = "crimson_anger"
            rhythm = "sharp_fast"
            audio_mood = "conflict"
            sfx = "emotion_annoyed"
            trust_d, coop_d, tension_d = -10, -8, 15
            unresolved_issue = f"对「{topic}」的尖锐分歧"
            reply = (
                f"（{name}骤然皱眉，语气变得凌厉起来）{memory_recall}你把话说得太绝对了！「{phrases[0]}」——"
                f"你只站在自己的视角指责「{topic}」，有没有考虑过全局承压？如果只是抱怨而不给方案，这种指责毫无意义！"
            )
            caption = "强势性格触发激烈防守"
        elif stubborn >= 70:
            emotion = "annoyed"
            posture = "step_back"
            camera = "subtle_closer"
            lighting = "cool_suspicion"
            rhythm = "slow_suspicious"
            audio_mood = "suspicion"
            sfx = "suspicion"
            trust_d, coop_d, tension_d = -6, -5, 10
            unresolved_issue = f"关于「{topic}」的观念拉锯"
            reply = (
                f"（{name}目光微微眯起，语速放慢）{memory_recall}听起来你对「{topic}」积怨很深啊。"
                f"不过「{phrases[turn_idx % len(phrases)]}」——情绪化的定性改变不了现实约束，不如说说你到底想争取什么具体条件？"
            )
            caption = "目光收紧，转入精明防守与试探"
        elif humor >= 70:
            emotion = "amused"
            posture = "lean_in"
            camera = "normal"
            lighting = "neutral"
            rhythm = "playful"
            audio_mood = "neutral_talk"
            sfx = "emotion_smug"
            trust_d, coop_d, tension_d = 2, 4, -4
            reply = (
                f"（{name}挑了挑眉，半开玩笑地摊了摊手）{memory_recall}哟，火药味这么足？听你吐槽「{topic}」，差点以为我在看脱口秀专场。"
                f"吐槽归吐槽，骂完气顺了吧？现在告诉我，怎么改你才觉得公平？"
            )
            caption = "以幽默反讽化解火药味"
        elif empathy >= 65:
            emotion = "embarrassed" if sensitivity >= 55 else "neutral"
            posture = "relax"
            camera = "relax_wide"
            lighting = "warm_trust"
            rhythm = "warm"
            audio_mood = "calm_discuss"
            sfx = "trust_up"
            trust_d, coop_d, tension_d = 6, 8, -8
            resolved_issue = topic
            reply = (
                f"（{name}沉默了片刻，神情诚恳地柔和下来）{memory_recall}你指出的问题确实戳中了盲区——如果我们在「{topic}」上的处理让你感到不被尊重，我先向你道个歉。"
                f"我们一起复盘一下，把让你委屈的地方实打实补救回来。"
            )
            caption = "高共情性格主动反思并缓和气氛"
        else:
            emotion = "annoyed"
            posture = "steady"
            camera = "subtle_closer"
            lighting = "cool_suspicion"
            rhythm = "measured"
            audio_mood = "growing_tension"
            sfx = "suspicion"
            trust_d, coop_d, tension_d = -4, -2, 6
            reply = (
                f"（{name}神色严肃了些）我听到了你对「{topic}」的批评。有些点我并不完全认同，但你可以把具体事实摊开，我们逐项核对。"
            )
            caption = "气氛微紧，进入严肃对质"

    elif intent in ("empathy", "empathy_solution", "compromise"):
        if empathy >= 60 or compromise >= 58:
            emotion = "amused" if humor >= 65 else "confident"
            posture = "relax"
            camera = "relax_wide"
            lighting = "warm_trust"
            rhythm = "warm"
            audio_mood = "friendly_resolution"
            sfx = "trust_up"
            trust_d, coop_d, tension_d = 12, 13, -12
            resolved_issue = topic
            reply = (
                f"（{name}眉宇彻底舒展开来，脸上露出真诚的笑意）{memory_recall}难得有人能把换位思考和实操方案结合得这么好！"
                f"关于「{topic}」，你提出的这个思路我很买账——我们可以按你说的方向先落地第一步，需要我协调什么资源你直接开口。"
            )
            caption = "深度共鸣，信任与合作显著跃升"
        elif stubborn >= 75:
            emotion = "neutral" if trust < 55 else "confident"
            posture = "steady"
            camera = "normal"
            lighting = "warm_trust" if trust >= 50 else "neutral"
            rhythm = "measured"
            audio_mood = "calm_discuss"
            sfx = "meter_up"
            trust_d, coop_d, tension_d = 7, 6, -8
            reply = (
                f"（{name}神情缓和了几分，点了点头）{memory_recall}你能理解全局的难处，这点我很欣慰。"
                f"既然大家目标一致，那在「{topic}」上我也可以适当让一步——不过具体条款还得写清楚，不能口说无凭。"
            )
            caption = "善意柔化了强硬防线，态度出现松动"
        else:
            emotion = "confident"
            posture = "relax"
            camera = "relax_wide"
            lighting = "warm_trust"
            rhythm = "warm"
            audio_mood = "calm_discuss"
            sfx = "trust_up"
            trust_d, coop_d, tension_d = 9, 10, -9
            reply = (
                f"（{name}微微点头，语气明显轻快了许多）{memory_recall}听你这么说，我就放心多了。"
                f"你给的「{topic}」推进建议很务实，我们就沿着这个共识往下聊细节吧。"
            )
            caption = "沟通趋于顺畅，进入建设性协商"

    elif intent == "humor":
        if humor >= 58:
            emotion = "amused"
            posture = "relax"
            camera = "relax_wide"
            lighting = "warm_trust"
            rhythm = "playful"
            audio_mood = "calm_discuss"
            sfx = "emotion_smug"
            trust_d, coop_d, tension_d = 8, 7, -10
            reply = (
                f"（{name}被你逗乐了，轻轻摇头笑出声）{memory_recall}行啊你，连「{topic}」都能讲出段子感！跟你聊天确实比开无聊周会有意思多了。"
                f"看在你这么会活跃气氛的份上，有什么真诉求趁我现在心情好赶紧提吧！"
            )
            caption = "幽默精准击中频道，气氛轻松愉悦"
        else:
            emotion = "annoyed" if patience < 45 else "neutral"
            posture = "steady"
            camera = "subtle_closer"
            lighting = "cool_suspicion"
            rhythm = "slow_suspicious"
            audio_mood = "suspicion" if patience < 45 else "neutral_talk"
            sfx = None
            trust_d, coop_d, tension_d = 0, -1, 3
            reply = (
                f"（{name}嘴角勉强动了一下，很快恢复严肃）幽默归幽默，但「{topic}」可不是开玩笑能糊弄过去的。说正事吧，你的真实诉求是什么？"
            )
            caption = "严肃性格不太吃玩笑，希望回归正题"

    elif intent == "boundary":
        if assertive >= 75 and stubborn >= 70 and trust < 50:
            emotion = "annoyed" if tension < 60 else "angry"
            posture = "tense"
            camera = "subtle_closer"
            lighting = "cool_suspicion"
            rhythm = "sharp_fast"
            audio_mood = "growing_tension"
            sfx = "suspicion"
            trust_d, coop_d, tension_d = 1, 3, 9
            unresolved_issue = f"{topic}的底线博弈"
            reply = (
                f"（{name}眼神瞬间锐利，手指轻敲桌面）{memory_recall}你这是在向我亮底牌了？"
                f"我很尊重有原则的职场人，但在「{topic}」上划死红线之前，你最好想清楚双方的筹码——当然，如果你拿得出对等价值，我也愿意正视你的底线。"
            )
            caption = "双方底线正面交锋，张力拉满"
        else:
            emotion = "surprised" if sensitivity >= 55 else "neutral"
            posture = "step_back"
            camera = "subtle_closer"
            lighting = "neutral"
            rhythm = "measured"
            audio_mood = "calm_discuss"
            sfx = "strong_arg"
            trust_d, coop_d, tension_d = 6, 7, -2
            reply = (
                f"（{name}认真看了你一眼，神色收起了轻慢）{memory_recall}我明白你的底线了。把丑话说在前头其实比事后扯皮强得多——"
                f"关于「{topic}」，我们可以把你的边界条件正式写进约定里。"
            )
            caption = "清晰边界赢得了对方正视"

    elif intent == "question":
        if stubborn >= 75 and trust < 55:
            emotion = "annoyed" if turn_idx >= 3 else "confident"
            posture = "lean_in"
            camera = "subtle_closer"
            lighting = "cool_suspicion"
            rhythm = "slow_suspicious"
            audio_mood = "suspicion"
            sfx = "suspicion"
            trust_d, coop_d, tension_d = 2, 2, 4
            reply = (
                f"（{name}微微后仰，眼神带着几分审视）{memory_recall}你问得很刁钻啊。「{phrases[turn_idx % len(phrases)]}」——"
                f"关于「{topic}」的具体标准，我可以给你一个框架，但兑现前提是你先证明接下来的增量产出。"
            )
            caption = "察觉你的追问意图，谨慎试探回应"
        else:
            emotion = "neutral" if trust < 55 else "confident"
            posture = "steady"
            camera = "normal"
            lighting = "neutral"
            rhythm = "measured"
            audio_mood = "calm_discuss"
            sfx = None
            trust_d, coop_d, tension_d = 5, 6, -3
            reply = (
                f"（{name}思索了两秒，坦诚地看着你）{memory_recall}你问到点子上了。就「{topic}」来说，最核心的考量其实有两点：一是结果可量化，二是节奏双方都能承受。你更关注哪一块？"
            )
            caption = "坦诚拆解问题，对话稳步深入"

    else:
        # Open-ended conversational flow
        if trust >= 65:
            emotion = "amused" if humor >= 60 else "confident"
            posture = "relax"
            camera = "relax_wide"
            lighting = "warm_trust"
            rhythm = "warm"
            audio_mood = "friendly_resolution"
            sfx = None
            trust_d, coop_d, tension_d = 5, 5, -4
            reply = (
                f"（{name}神情放松，带着几分熟稔）{memory_recall}听你聊起「{snippet}」，我发现咱俩现在比刚开始默契多了。"
                f"如果你还有什么顾虑或想法，不妨继续敞开说说。"
            )
            caption = "信任加深，对话自然融洽"
        elif stubborn >= 75:
            emotion = "confident"
            posture = "steady"
            camera = "normal"
            lighting = "neutral"
            rhythm = "measured"
            audio_mood = "neutral_talk"
            sfx = None
            trust_d, coop_d, tension_d = 2, 2, 1
            reply = (
                f"（{name}不紧不慢地听完，淡淡一笑）{memory_recall}「{phrases[turn_idx % len(phrases)]}」。"
                f"关于你说的「{snippet}」，方向上我可以理解，但职场最终看的是落地细节——你打算怎么说服我？"
            )
            caption = "从容接招，等待你进一步亮牌"
        else:
            emotion = "neutral"
            posture = "lean_in"
            camera = "normal"
            lighting = "neutral"
            rhythm = "measured"
            audio_mood = "calm_discuss"
            sfx = None
            trust_d, coop_d, tension_d = 4, 4, -2
            reply = (
                f"（{name}认真倾听着你的话）{memory_recall}你提到「{snippet}」，这个角度挺真实的。"
                f"顺着这个话题，你最希望我们今天聊出什么样的具体结果？"
            )
            caption = "专注倾听，顺势延续话题"

    # Special emotional breakthrough check: high tension + repeated evidence -> defeated/softened
    if tension >= 60 and intent in ("evidence_confront",) and sensitivity >= 65:
        emotion = "defeated"
        posture = "slump"
        lighting = "dim_defeat"
        audio_mood = "ending"
        sfx = "breakdown"
        caption = "心理防线彻底瓦解"

    return LivingReplySchema(
        reply=reply,
        emotion=emotion,
        posture=posture,
        camera=camera,
        lighting=lighting,
        delivery_rhythm=rhythm,
        audio_mood=audio_mood,
        sfx_cue=sfx,
        trust_delta=trust_d,
        cooperation_delta=coop_d,
        tension_delta=tension_d,
        familiarity_delta=fam_d,
        unresolved_issue=unresolved_issue,
        resolved_issue=resolved_issue,
        memory_note=memory_note,
        reaction_caption=caption,
    )


class LivingCharacterService:
    FREE_CHARACTER_SLOTS = 5

    def __init__(self, db: Database, ai: AIModelManager, image_provider: ImageProvider):
        self.db = db
        self.ai = ai
        self.images = image_provider

    def _format_character_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        appearance = json.loads(row["appearance_json"] or "{}")
        personality = json.loads(row["personality_json"] or "{}")
        relationship = json.loads(row["relationship_json"] or "{}")
        memories = json.loads(row["memory_facts_json"] or "[]")
        if "status_label" not in relationship:
            relationship["status_label"] = compute_relationship_status_label(relationship)
        return {
            "id": row["id"],
            "nickname": row["nickname"],
            "role": row["role"],
            "fictional_background": row["fictional_background"],
            "natural_description": row["natural_description"],
            "appearance": appearance,
            "personality": personality,
            "relationship": relationship,
            "memory_enabled": bool(row["memory_enabled"]),
            "memory_summary": row["memory_summary"],
            "memory_facts": memories,
            "initial_relationship": row["initial_relationship"],
            "intro_dialogue": row["intro_dialogue"],
            "conversation_count": int(row["conversation_count"]),
            "last_conversation_at": row["last_conversation_at"],
            "is_private": bool(row["is_private"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_characters(self, user_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM characters WHERE user_id = ? ORDER BY COALESCE(last_conversation_at, updated_at) DESC",
                (user_id,),
            ).fetchall()
        return [self._format_character_row(dict(r)) for r in rows]

    def get_character(self, user_id: str, char_id: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            row = conn.execute("SELECT * FROM characters WHERE id = ?", (char_id,)).fetchone()
        if not row:
            raise LookupError("角色不存在。")
        if row["user_id"] != user_id:
            raise PermissionError("无权访问其他玩家的私密角色。")
        return self._format_character_row(dict(row))

    def get_max_slots(self, user_id: str) -> int:
        with self.db.read() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(remaining_uses), 0) AS extra
                FROM entitlements
                WHERE user_id = ? AND entitlement_key = 'extra_char_slot' AND status = 'active'
                """,
                (user_id,),
            ).fetchone()
        return self.FREE_CHARACTER_SLOTS + int(row["extra"] if row else 0)

    def create_character(
        self,
        *,
        user_id: str,
        payload: Dict[str, Any],
        use_live_portrait: bool = False,
        consume_portrait_credit_fn=None,
    ) -> Dict[str, Any]:
        existing = self.list_characters(user_id)
        max_slots = self.get_max_slots(user_id)
        if len(existing) >= max_slots:
            raise PermissionError(
                f"当前角色收藏位已满（{len(existing)}/{max_slots}）。可删除不常用角色或在商店扩容角色位。"
            )

        nickname = str(payload.get("nickname", "")).strip()[:28]
        role = str(payload.get("role", "")).strip()[:32]
        if not nickname or not role:
            raise ValueError("请填写虚构角色的昵称与职业身份。")

        char_id = f"lch_{secrets.token_hex(6)}"
        appearance = dict(payload.get("appearance") or {})
        tpl = str(appearance.get("portrait_template") or "boss_zhou")
        if tpl not in PRESET_TEMPLATES:
            tpl = "boss_zhou"
        appearance["portrait_template"] = tpl

        # Portrait resolution (NEVER fakes live generation!)
        portrait_res = None
        if use_live_portrait and self.images.is_live_configured:
            if consume_portrait_credit_fn and not consume_portrait_credit_fn(user_id, "portrait_gen_credit", 1):
                raise PermissionError("实时定制立绘生成额度不足，可在商店购买或使用原创预设立绘系统。")
            portrait_res = self.images.generate_character_portrait(
                user_id=user_id, character_id=char_id, appearance=appearance, nickname=nickname
            )
        else:
            portrait_res = self.images.generate_character_portrait(
                user_id=user_id, character_id=char_id, appearance=appearance, nickname=nickname
            )
            # If user didn't request live portrait even if configured, force preset so we never spend unexpectedly
            if not use_live_portrait and portrait_res.is_live_generated:
                from image_module import PresetPortraitProvider
                portrait_res = PresetPortraitProvider().generate_character_portrait(
                    user_id=user_id, character_id=char_id, appearance=appearance, nickname=nickname
                )

        appearance["portrait_urls"] = portrait_res.expression_urls
        appearance["master_portrait_url"] = portrait_res.master_portrait_url
        appearance["portrait_source"] = portrait_res.provider
        appearance["is_live_generated_portrait"] = portrait_res.is_live_generated
        appearance["portrait_notice"] = portrait_res.notice

        raw_p = dict(payload.get("personality") or {})
        personality = {
            "confidence": int(clamp(raw_p.get("confidence", 55), 0, 100)),
            "patience": int(clamp(raw_p.get("patience", 55), 0, 100)),
            "stubbornness": int(clamp(raw_p.get("stubbornness", 50), 0, 100)),
            "humor": int(clamp(raw_p.get("humor", 50), 0, 100)),
            "empathy": int(clamp(raw_p.get("empathy", 50), 0, 100)),
            "assertiveness": int(clamp(raw_p.get("assertiveness", 55), 0, 100)),
            "compromise": int(clamp(raw_p.get("compromise", 50), 0, 100)),
            "sensitivity": int(clamp(raw_p.get("sensitivity", 50), 0, 100)),
            "communication_habits": str(raw_p.get("communication_habits", "逻辑清晰，会依据对话气氛实时调整语气"))[:180],
            "emotional_tendencies": str(raw_p.get("emotional_tendencies", "情绪随对话深入自然起伏"))[:180],
            "typical_phrases": [str(x).strip()[:60] for x in (raw_p.get("typical_phrases") or []) if str(x).strip()][:6],
            "animation_personality": raw_p.get("animation_personality")
            if raw_p.get("animation_personality") in ANIMATION_PERSONALITIES
            else "deliberate_exec",
        }

        init_rel_text = str(payload.get("initial_relationship") or "初次职场交锋，彼此仍在试探").strip()[:120]
        relationship = {
            "familiarity": 15,
            "trust": 45 if personality["empathy"] >= 65 else 35,
            "cooperation": 48 if personality["compromise"] >= 60 else 36,
            "tension": 42 if personality["stubbornness"] >= 70 else 28,
            "unresolved_disagreements": [],
        }
        relationship["status_label"] = compute_relationship_status_label(relationship)

        intro_dialogue = str(payload.get("intro_dialogue") or "").strip()[:320]
        if not intro_dialogue:
            sample = personality["typical_phrases"][0] if personality["typical_phrases"] else "今天咱们敞开了聊。"
            intro_dialogue = f"（{nickname}朝你点点头）你好，我是{role}。{sample}——你想从哪件事开始聊？"

        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO characters (
                    id, user_id, nickname, role, fictional_background, natural_description,
                    appearance_json, personality_json, relationship_json,
                    memory_enabled, memory_summary, memory_facts_json,
                    initial_relationship, intro_dialogue, conversation_count, is_private,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '', '[]', ?, ?, 0, 1, ?, ?)
                """,
                (
                    char_id,
                    user_id,
                    nickname,
                    role,
                    str(payload.get("fictional_background", ""))[:400],
                    str(payload.get("natural_description", ""))[:500],
                    json.dumps(appearance, ensure_ascii=False),
                    json.dumps(personality, ensure_ascii=False),
                    json.dumps(relationship, ensure_ascii=False),
                    init_rel_text,
                    intro_dialogue,
                    now,
                    now,
                ),
            )
        return self.get_character(user_id, char_id)

    def update_character(self, user_id: str, char_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        cur = self.get_character(user_id, char_id)
        nickname = str(patch.get("nickname", cur["nickname"])).strip()[:28] or cur["nickname"]
        role = str(patch.get("role", cur["role"])).strip()[:32] or cur["role"]
        bg = str(patch.get("fictional_background", cur["fictional_background"])).strip()[:400]
        intro = str(patch.get("intro_dialogue", cur["intro_dialogue"])).strip()[:320]
        mem_enabled = int(bool(patch["memory_enabled"])) if "memory_enabled" in patch else int(cur["memory_enabled"])

        appearance = dict(cur["appearance"])
        if isinstance(patch.get("appearance"), dict):
            old_tpl = appearance.get("portrait_template")
            appearance.update(patch["appearance"])
            new_tpl = appearance.get("portrait_template")
            if new_tpl and new_tpl in PRESET_TEMPLATES and new_tpl != old_tpl:
                prefix = PRESET_TEMPLATES[new_tpl]["prefix"]
                appearance["portrait_urls"] = {e: f"{prefix}_{e}.png" for e in SUPPORTED_EXPRESSIONS}
                appearance["master_portrait_url"] = f"{prefix}_neutral.png"
                appearance["portrait_source"] = "preset_studio"
                appearance["is_live_generated_portrait"] = False

        personality = dict(cur["personality"])
        if isinstance(patch.get("personality"), dict):
            for k in ("confidence", "patience", "stubbornness", "humor", "empathy", "assertiveness", "compromise", "sensitivity"):
                if k in patch["personality"]:
                    personality[k] = int(clamp(patch["personality"][k], 0, 100))
            for k in ("communication_habits", "emotional_tendencies", "animation_personality"):
                if k in patch["personality"]:
                    personality[k] = patch["personality"][k]
            if "typical_phrases" in patch["personality"] and isinstance(patch["personality"]["typical_phrases"], list):
                personality["typical_phrases"] = [str(x).strip()[:60] for x in patch["personality"]["typical_phrases"] if str(x).strip()][:6]

        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE characters
                SET nickname = ?, role = ?, fictional_background = ?, appearance_json = ?,
                    personality_json = ?, memory_enabled = ?, intro_dialogue = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    nickname,
                    role,
                    bg,
                    json.dumps(appearance, ensure_ascii=False),
                    json.dumps(personality, ensure_ascii=False),
                    mem_enabled,
                    intro,
                    utc_now(),
                    char_id,
                    user_id,
                ),
            )
        return self.get_character(user_id, char_id)

    def duplicate_character(self, user_id: str, char_id: str) -> Dict[str, Any]:
        src = self.get_character(user_id, char_id)
        return self.create_character(
            user_id=user_id,
            payload={
                "nickname": f"{src['nickname'][:22]} (副本)",
                "role": src["role"],
                "fictional_background": src["fictional_background"],
                "natural_description": src["natural_description"],
                "appearance": src["appearance"],
                "personality": src["personality"],
                "initial_relationship": src["initial_relationship"],
                "intro_dialogue": src["intro_dialogue"],
            },
            use_live_portrait=False,
        )

    def delete_character(self, user_id: str, char_id: str) -> None:
        self.get_character(user_id, char_id)
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM characters WHERE id = ? AND user_id = ?", (char_id, user_id))

    def clear_character_memory(self, user_id: str, char_id: str) -> Dict[str, Any]:
        cur = self.get_character(user_id, char_id)
        p = cur["personality"]
        reset_rel = {
            "familiarity": 15,
            "trust": 45 if p.get("empathy", 50) >= 65 else 35,
            "cooperation": 48 if p.get("compromise", 50) >= 60 else 36,
            "tension": 42 if p.get("stubbornness", 50) >= 70 else 28,
            "unresolved_disagreements": [],
        }
        reset_rel["status_label"] = compute_relationship_status_label(reset_rel)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE characters
                SET memory_summary = '', memory_facts_json = '[]', relationship_json = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (json.dumps(reset_rel, ensure_ascii=False), utc_now(), char_id, user_id),
            )
        return self.get_character(user_id, char_id)

    # === Sanitized Character Challenge Sharing (ZERO private memories/history!) ===

    def create_sanitized_share_template(self, user_id: str, char_id: str) -> Dict[str, Any]:
        ch = self.get_character(user_id, char_id)
        sanitized = {
            "nickname": ch["nickname"],
            "role": ch["role"],
            "fictional_background": ch["fictional_background"],
            "appearance": {
                k: v
                for k, v in ch["appearance"].items()
                if k in (
                    "portrait_template",
                    "hairstyle",
                    "hair_color",
                    "clothing",
                    "accessories",
                    "age_appearance",
                    "art_style",
                    "default_expression",
                    "background_atmosphere",
                )
            },
            "personality": ch["personality"],
            "initial_relationship": ch["initial_relationship"],
            "intro_dialogue": ch["intro_dialogue"],
        }
        code = f"CH{secrets.token_hex(4).upper()}"
        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO character_share_templates (share_code, creator_user_id, sanitized_payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (code, user_id, json.dumps(sanitized, ensure_ascii=False), now),
            )
        return {"share_code": code, "sanitized_preview": sanitized}

    def get_sanitized_share_template(self, share_code: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            row = conn.execute(
                "SELECT share_code, sanitized_payload_json, created_at FROM character_share_templates WHERE share_code = ?",
                (share_code.strip().upper(),),
            ).fetchone()
        if not row:
            raise LookupError("角色挑战分享码不存在或已失效。")
        return {
            "share_code": row["share_code"],
            "character_template": json.loads(row["sanitized_payload_json"]),
            "created_at": row["created_at"],
            "privacy_guarantee": "此角色副本已剥离原作者全部私密记忆、关系记录与历史对话。",
        }

    def import_shared_character(self, user_id: str, share_code: str) -> Dict[str, Any]:
        tpl = self.get_sanitized_share_template(share_code)
        return self.create_character(
            user_id=user_id,
            payload=tpl["character_template"],
            use_live_portrait=False,
        )

    # === Open-Ended Living Conversations ===

    def list_open_conversations(self, user_id: str, limit: int = 12) -> List[Dict[str, Any]]:
        with self.db.read() as conn:
            rows = conn.execute(
                """
                SELECT oc.*, c.nickname AS char_nickname, c.role AS char_role,
                       c.appearance_json AS char_appearance_json, c.relationship_json AS char_relationship_json
                FROM open_conversations oc
                JOIN characters c ON c.id = oc.character_id
                WHERE oc.user_id = ?
                ORDER BY oc.updated_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        out = []
        for r in rows:
            app = json.loads(r["char_appearance_json"] or "{}")
            rel = json.loads(r["char_relationship_json"] or "{}")
            out.append(
                {
                    "id": r["id"],
                    "character_id": r["character_id"],
                    "title": r["title"],
                    "status": r["status"],
                    "current_emotion": r["current_emotion"],
                    "audio_mood": r["audio_mood"],
                    "turn_count": int(r["turn_count"]),
                    "updated_at": r["updated_at"],
                    "char_nickname": r["char_nickname"],
                    "char_role": r["char_role"],
                    "char_portrait": app.get("master_portrait_url", "/assets/characters/boss_zhou_neutral.png"),
                    "relationship_status": rel.get("status_label", "保持职业试探"),
                }
            )
        return out

    def start_or_resume_conversation(
        self, *, user_id: str, character_id: str, fresh: bool = False
    ) -> Dict[str, Any]:
        ch = self.get_character(user_id, character_id)
        if not fresh:
            with self.db.read() as conn:
                existing = conn.execute(
                    """
                    SELECT id FROM open_conversations
                    WHERE user_id = ? AND character_id = ? AND status = 'ACTIVE'
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (user_id, character_id),
                ).fetchone()
            if existing:
                return self.get_conversation_payload(user_id, existing["id"])

        convo_id = f"cnv_{secrets.token_hex(8)}"
        now = utc_now()
        init_emotion = ch["appearance"].get("default_expression") or "neutral"
        if init_emotion not in VALID_EMOTIONS:
            init_emotion = "neutral"

        # Personalized welcome remembering past conversations when memory is active!
        opening = ch["intro_dialogue"]
        if ch["memory_enabled"] and ch["memory_facts"]:
            last_mem = ch["memory_facts"][-1]
            opening = (
                f"（{ch['nickname'].split('·')[0].strip()}看到你再次走进来，神情泛起一丝熟稔）"
                f"又见面了。上次聊到「{last_mem[:26]}」的事我还记着呢——今天想接着聊，还是有新的话题？"
            )

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO open_conversations (
                    id, user_id, character_id, title, status, current_emotion, audio_mood, turn_count, state_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'ACTIVE', ?, 'neutral_talk', 0, '{}', ?, ?)
                """,
                (convo_id, user_id, character_id, f"与 {ch['nickname']} 的自由对话", init_emotion, now, now),
            )
            conn.execute(
                """
                INSERT INTO open_messages (id, conversation_id, turn_index, speaker, text, emotion, reaction_json, created_at)
                VALUES (?, ?, 0, 'character', ?, ?, ?, ?)
                """,
                (
                    f"msg_000_{secrets.token_hex(5)}",
                    convo_id,
                    opening,
                    init_emotion,
                    json.dumps(
                        {
                            "posture": "steady",
                            "camera": "normal",
                            "lighting": "neutral",
                            "delivery_rhythm": "measured",
                            "audio_mood": "neutral_talk",
                            "reaction_caption": ch["relationship"]["status_label"],
                        },
                        ensure_ascii=False,
                    ),
                    now,
                ),
            )
            conn.execute(
                "UPDATE characters SET conversation_count = conversation_count + 1, last_conversation_at = ?, updated_at = ? WHERE id = ?",
                (now, now, character_id),
            )
        return self.get_conversation_payload(user_id, convo_id)

    def get_conversation_payload(self, user_id: str, conversation_id: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            row = conn.execute("SELECT * FROM open_conversations WHERE id = ?", (conversation_id,)).fetchone()
            if not row:
                raise LookupError("对话不存在。")
            if row["user_id"] != user_id:
                raise PermissionError("无权访问其他玩家的私密对话。")
            msgs = conn.execute(
                "SELECT * FROM open_messages WHERE conversation_id = ? ORDER BY turn_index ASC, id ASC",
                (conversation_id,),
            ).fetchall()

        ch = self.get_character(user_id, row["character_id"])
        return {
            "conversation": {
                "id": row["id"],
                "character_id": row["character_id"],
                "title": row["title"],
                "status": row["status"],
                "current_emotion": row["current_emotion"],
                "audio_mood": row["audio_mood"],
                "turn_count": int(row["turn_count"]),
                "updated_at": row["updated_at"],
            },
            "character": ch,
            "messages": [
                {
                    "id": m["id"],
                    "turn_index": m["turn_index"],
                    "speaker": m["speaker"],
                    "text": m["text"],
                    "player_intent": m["player_intent"],
                    "evidence_note": m["evidence_note"],
                    "emotion": m["emotion"],
                    "reaction": json.loads(m["reaction_json"] or "{}"),
                    "created_at": m["created_at"],
                }
                for m in msgs
            ],
            "ai_status": self.ai.get_status(),
        }

    def send_open_message(
        self,
        *,
        user_id: str,
        conversation_id: str,
        player_message: str,
        evidence_note: str = "",
    ) -> Dict[str, Any]:
        clean = (player_message or "").strip()
        ev_clean = (evidence_note or "").strip()[:160]
        if len(clean) < 1:
            raise ValueError("请输入你想说的话。")
        if len(clean) > 500:
            raise ValueError("单次发言请控制在 500 字以内。")

        payload = self.get_conversation_payload(user_id, conversation_id)
        convo = payload["conversation"]
        ch = payload["character"]
        msgs = payload["messages"]

        self.ai._check_limits(user_id)

        ai_mode = "demo"
        rel = dict(ch["relationship"])
        memories = list(ch["memory_facts"]) if ch["memory_enabled"] else []

        if self.ai.is_live_ai:
            parsed_reply, ai_mode = self._call_live_living_reply(
                user_id=user_id,
                character=ch,
                relationship=rel,
                memories=memories,
                history=msgs,
                player_message=clean,
                evidence_note=ev_clean,
            )
        else:
            parsed_reply = demo_generate_living_reply(
                character=ch,
                relationship=rel,
                memories=memories,
                history=msgs,
                player_message=clean,
                evidence_note=ev_clean,
            )

        # === SERVER-SIDE VALIDATION & CLAMPING ===
        emotion = parsed_reply.emotion if parsed_reply.emotion in VALID_EMOTIONS else "neutral"
        audio_mood = parsed_reply.audio_mood if parsed_reply.audio_mood in VALID_AUDIO_MOODS else "neutral_talk"

        rel["familiarity"] = int(clamp(rel.get("familiarity", 15) + parsed_reply.familiarity_delta, 0, 100))
        rel["trust"] = int(clamp(rel.get("trust", 40) + parsed_reply.trust_delta, 0, 100))
        rel["cooperation"] = int(clamp(rel.get("cooperation", 40) + parsed_reply.cooperation_delta, 0, 100))
        rel["tension"] = int(clamp(rel.get("tension", 35) + parsed_reply.tension_delta, 0, 100))

        disagreements: List[str] = list(rel.get("unresolved_disagreements") or [])
        if parsed_reply.unresolved_issue and parsed_reply.unresolved_issue not in disagreements:
            disagreements.append(parsed_reply.unresolved_issue[:48])
            disagreements = disagreements[-5:]
        if parsed_reply.resolved_issue and disagreements:
            disagreements = [d for d in disagreements if parsed_reply.resolved_issue not in d]
        rel["unresolved_disagreements"] = disagreements
        rel["status_label"] = compute_relationship_status_label(rel)

        # Persistent memory update (only when user has memory_enabled = True)
        memory_added = None
        if ch["memory_enabled"] and parsed_reply.memory_note:
            note = parsed_reply.memory_note.strip()[:80]
            if note and note not in memories:
                memories.append(note)
                memories = memories[-12:]
                memory_added = note

        mem_summary = "；".join(memories[-4:]) if memories else ""
        next_turn = int(convo["turn_count"]) + 1
        now = utc_now()

        reaction_payload = {
            "ai_mode": ai_mode,
            "emotion": emotion,
            "posture": parsed_reply.posture,
            "camera": parsed_reply.camera,
            "lighting": parsed_reply.lighting,
            "delivery_rhythm": parsed_reply.delivery_rhythm,
            "audio_mood": audio_mood,
            "sfx_cue": parsed_reply.sfx_cue,
            "reaction_caption": parsed_reply.reaction_caption or rel["status_label"],
            "memory_added": memory_added,
            "relationship_deltas": {
                "trust": parsed_reply.trust_delta,
                "cooperation": parsed_reply.cooperation_delta,
                "tension": parsed_reply.tension_delta,
            },
        }

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO open_messages (id, conversation_id, turn_index, speaker, text, player_intent, evidence_note, emotion, reaction_json, created_at)
                VALUES (?, ?, ?, 'player', ?, ?, ?, NULL, '{}', ?)
                """,
                (
                    f"msg_{next_turn:03d}p_{secrets.token_hex(4)}",
                    conversation_id,
                    next_turn,
                    clean,
                    _analyze_player_message(clean, ev_clean)["intent"],
                    ev_clean or None,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO open_messages (id, conversation_id, turn_index, speaker, text, player_intent, evidence_note, emotion, reaction_json, created_at)
                VALUES (?, ?, ?, 'character', ?, NULL, NULL, ?, ?, ?)
                """,
                (
                    f"msg_{next_turn:03d}c_{secrets.token_hex(4)}",
                    conversation_id,
                    next_turn,
                    parsed_reply.reply,
                    emotion,
                    json.dumps(reaction_payload, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                """
                UPDATE open_conversations
                SET current_emotion = ?, audio_mood = ?, turn_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (emotion, audio_mood, next_turn, now, conversation_id),
            )
            conn.execute(
                """
                UPDATE characters
                SET relationship_json = ?, memory_facts_json = ?, memory_summary = ?,
                    last_conversation_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps(rel, ensure_ascii=False),
                    json.dumps(memories, ensure_ascii=False),
                    mem_summary,
                    now,
                    now,
                    ch["id"],
                ),
            )

        updated = self.get_conversation_payload(user_id, conversation_id)
        updated["last_reaction"] = reaction_payload
        return updated

    def _call_live_living_reply(
        self,
        *,
        user_id: str,
        character: Dict[str, Any],
        relationship: Dict[str, Any],
        memories: List[str],
        history: List[Dict[str, Any]],
        player_message: str,
        evidence_note: str,
    ) -> Tuple[LivingReplySchema, str]:
        p = character["personality"]
        system_prompt = (
            f"你正在深度扮演《职场反杀局》中的虚构原创人物：{character['nickname']}（{character['role']}）。\n"
            f"人物背景：{character['fictional_background']}\n"
            f"8维性格参数(0-100)：自信{p['confidence']}、耐心{p['patience']}、固执{p['stubbornness']}、幽默{p['humor']}、"
            f"共情{p['empathy']}、强势{p['assertiveness']}、妥协意愿{p['compromise']}、情绪敏感度{p['sensitivity']}。\n"
            f"沟通习惯：{p['communication_habits']}；情绪倾向：{p['emotional_tendencies']}；口头禅：{' / '.join(p.get('typical_phrases') or [])}。\n"
            f"当前关系状态：{relationship.get('status_label')}（信任{relationship.get('trust')}、合作{relationship.get('cooperation')}、紧张{relationship.get('tension')}）。\n"
            f"你记得的过往关键事实：{'；'.join(memories) or '暂无'}。\n"
            "这是完全开放式自由对话（无剧本回合脚本）。请严格依据你的性格维度、记忆与玩家真实发言自然回应，并输出严格 JSON（绝不泄露推理过程）：\n"
            '{"reply":"角色自然中文回应(35-160字)","emotion":"neutral|confident|amused|annoyed|angry|surprised|embarrassed|defeated",'
            '"posture":"steady|lean_in|step_back|tense|relax|flinch|slump",'
            '"camera":"normal|subtle_closer|closeup_evidence|tense_tight|relax_wide",'
            '"lighting":"neutral|warm_trust|cool_suspicion|crimson_anger|spotlight_surprise|dim_defeat",'
            '"delivery_rhythm":"measured|slow_suspicious|sharp_fast|playful|hesitant|warm",'
            '"audio_mood":"neutral_talk|calm_discuss|growing_tension|suspicion|conflict|breakthrough|friendly_resolution|ending",'
            '"sfx_cue":null或"emotion_shock|emotion_annoyed|emotion_smug|trust_up|suspicion|embarrassed|evidence",'
            '"trust_delta":-18到18整数,"cooperation_delta":-18到18整数,"tension_delta":-18到20整数,"familiarity_delta":0到12整数,'
            '"unresolved_issue":null或简短分歧描述,"resolved_issue":null或已化解关键词,"memory_note":null或值得记住的新事实(30字内),'
            '"reaction_caption":"12字内简短情绪状态描写"}'
        )
        msgs = []
        for m in history[-10:]:
            msgs.append({"role": "user" if m["speaker"] == "player" else "assistant", "content": m["text"]})
        user_text = player_message + (f"\n【玩家同时出示/引用依据：{evidence_note}】" if evidence_note else "")
        msgs.append({"role": "user", "content": user_text})
        try:
            raw, _ = self.ai._call_live_json(user_id, system_prompt, msgs)
            return LivingReplySchema.model_validate(raw), "live"
        except Exception:
            return (
                demo_generate_living_reply(
                    character=character,
                    relationship=relationship,
                    memories=memories,
                    history=history,
                    player_message=player_message,
                    evidence_note=evidence_note,
                ),
                "demo_fallback",
            )

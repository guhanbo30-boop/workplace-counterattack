"""Server-authoritative product catalog with provisional prices (pending owner approval before live sales)."""

from __future__ import annotations

from typing import Dict, List, Optional
from .interfaces import EntitlementGrantSpec, ProductSpec

PRODUCT_CATALOG: Dict[str, ProductSpec] = {
    "scenario_blame": ProductSpec(
        product_id="scenario_blame",
        name="付费剧本：甩锅风暴眼",
        english_name="Premium Scenario: The Blame-Shifting Manager",
        description="解锁高压职场惊悚剧本《甩锅风暴眼》，直面太极宗师陈主管，用证据链完成绝地反击。（初始支付验证目标商品）",
        price_fen=199,
        grants=(EntitlementGrantSpec("scenario:blame", "permanent", 1),),
        is_provisional_price=True,
        is_primary_validation_target=True,
        badge="首推验证",
    ),
    "scenario_client": ProductSpec(
        product_id="scenario_client",
        name="付费剧本：甲方修罗场",
        english_name="Premium Scenario: The Impossible Client",
        description="解锁荒诞谈判喜剧《甲方修罗场》，与五彩斑斓黑顾老板极限博弈，守住项目预算与交付底线。",
        price_fen=199,
        grants=(EntitlementGrantSpec("scenario:client", "permanent", 1),),
        is_provisional_price=True,
        badge="人气剧本",
    ),
    "scenario_pass": ProductSpec(
        product_id="scenario_pass",
        name="全剧本通行证",
        english_name="Premium Scenario Pass",
        description="一次性永久解锁当前已上线全部付费剧本（《甩锅风暴眼》+《甲方修罗场》）。透明定价，无自动续费。",
        price_fen=399,
        grants=(
            EntitlementGrantSpec("scenario:blame", "permanent", 1),
            EntitlementGrantSpec("scenario:client", "permanent", 1),
        ),
        is_provisional_price=True,
        badge="超值合集",
    ),
    "high_eq_card": ProductSpec(
        product_id="high_eq_card",
        name="高情商锦囊卡 ×3",
        english_name="High-EQ Response Card (3 Uses)",
        description="获得 3 次局内战略话术推演额度，每次可生成柔和/犀利/数据流三条高情商回应参考。",
        price_fen=99,
        grants=(EntitlementGrantSpec("high_eq_hint", "consumable", 3),),
        is_provisional_price=True,
        badge="实战道具",
    ),
    "char_pack": ProductSpec(
        product_id="char_pack",
        name="自定义角色扩展包",
        english_name="Character Expansion Pack",
        description="永久解锁更多虚构角色外观配件、高级办公场景背景、高级人格设定与噩梦难度对局。",
        price_fen=299,
        grants=(EntitlementGrantSpec("custom_char_expansion", "permanent", 1),),
        is_provisional_price=True,
        badge="创意工坊",
    ),
    "portrait_credits_5": ProductSpec(
        product_id="portrait_credits_5",
        name="定制 AI 角色立绘生成包 ×5",
        english_name="Custom Portrait Generation Credits (5 Uses)",
        description="用于调用阿里云百炼 Qwen-Image / 通义万相实时生成 5 次专属原创虚构角色主立绘（按次核算成本，无无限生图风险）。",
        price_fen=499,
        grants=(EntitlementGrantSpec("portrait_gen_credit", "consumable", 5),),
        is_provisional_price=True,
        badge="AI 生图额度",
    ),
    "expression_pack_1": ProductSpec(
        product_id="expression_pack_1",
        name="角色 8 表情一致性扩展包 ×1",
        english_name="Consistent Expression Pack (8 Variants)",
        description="基于已保存的角色主立绘参考图，一次性生成完整 8 种情绪变体并持久缓存复用（绝不每次聊天重复扣费）。",
        price_fen=299,
        grants=(EntitlementGrantSpec("expression_pack_credit", "consumable", 1),),
        is_provisional_price=True,
        badge="表情一致性",
    ),
    "char_slots_5": ProductSpec(
        product_id="char_slots_5",
        name="角色收藏位扩容 (+5 个角色位)",
        english_name="Additional Character Slots (+5)",
        description="免费玩家默认拥有 5 个私密角色收藏位；购买后永久额外增加 5 个角色位。",
        price_fen=199,
        grants=(EntitlementGrantSpec("extra_char_slot", "consumable", 5),),
        is_provisional_price=True,
        badge="收藏扩容",
    ),
    "convo_boost_50": ProductSpec(
        product_id="convo_boost_50",
        name="深度自由对话额度包 (+50 轮)",
        english_name="Additional Conversation Allowance (+50 Turns)",
        description="为实时大模型开放式对话额外补充 50 轮高情商记忆交互额度（按可控成本核定）。",
        price_fen=199,
        grants=(EntitlementGrantSpec("convo_turn_credit", "consumable", 50),),
        is_provisional_price=True,
        badge="对话额度",
    ),
}


def get_product(product_id: str) -> Optional[ProductSpec]:
    return PRODUCT_CATALOG.get(product_id)


def list_products() -> List[Dict]:
    items = []
    for p in PRODUCT_CATALOG.values():
        items.append(
            {
                "product_id": p.product_id,
                "name": p.name,
                "english_name": p.english_name,
                "description": p.description,
                "price_fen": p.price_fen,
                "price_display": p.price_yuan_str,
                "currency": p.currency,
                "is_provisional_price": p.is_provisional_price,
                "is_primary_validation_target": p.is_primary_validation_target,
                "badge": p.badge,
                "grants": [
                    {
                        "entitlement_key": g.entitlement_key,
                        "grant_type": g.grant_type,
                        "quantity": g.quantity,
                    }
                    for g in p.grants
                ],
            }
        )
    return items

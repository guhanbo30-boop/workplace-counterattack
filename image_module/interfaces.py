"""
Chinese Image-Generation Provider Module (`image_module/`).
Evaluated & designed for Alibaba Cloud DashScope (Model Studio):
- Qwen-Image-3.0 / Qwen-Image-Edit (text-to-image + reference-image expression editing)
- Tongyi Wanxiang Wan2.7-Image / Wan2.7-Image-Pro (strong multi-image character consistency)
- Transparent PresetPortraitProvider fallback when live API credentials are absent
  (NEVER fakes image generation or misrepresents preset assets as newly generated portraits).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SUPPORTED_EXPRESSIONS: tuple[str, ...] = (
    "neutral",
    "confident",
    "amused",
    "annoyed",
    "angry",
    "surprised",
    "embarrassed",
    "defeated",
)

EXPRESSION_PROMPTS_CN: Dict[str, str] = {
    "neutral": "平静克制的职业中性表情，自然注视前方",
    "confident": "自信从容的微笑，眉宇笃定，略带掌控感",
    "amused": "轻松戏谑的浅笑，眼神带着几分调侃与兴味",
    "annoyed": "略显不耐烦与蹙眉，嘴角微抿，透露压抑的不悦",
    "angry": "严厉冷峻的怒意，紧锁眉头，目光锐利逼人",
    "surprised": "明显吃惊与错愕，睁大双眼，略带措手不及之感",
    "embarrassed": "被戳破后的局促尴尬，眼神略微躲闪，脸颊微红",
    "defeated": "气势瓦解后的疲惫挫败感，神情低落无奈",
}


@dataclass
class PortraitResult:
    success: bool
    provider: str
    model: str
    is_live_generated: bool
    master_portrait_url: str
    expression_urls: Dict[str, str]
    estimated_cost_cny: float = 0.0
    notice: str = ""
    pending_expressions: List[str] = field(default_factory=list)


class ImageProvider(ABC):
    @property
    @abstractmethod
    def provider_id(self) -> str:
        ...

    @property
    @abstractmethod
    def is_live_configured(self) -> bool:
        ...

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        ...

    @abstractmethod
    def generate_character_portrait(
        self,
        *,
        user_id: str,
        character_id: str,
        appearance: Dict[str, Any],
        nickname: str,
    ) -> PortraitResult:
        ...

    @abstractmethod
    def generate_expression_pack(
        self,
        *,
        user_id: str,
        character_id: str,
        master_portrait_path: str,
        appearance: Dict[str, Any],
        expressions: Optional[List[str]] = None,
    ) -> PortraitResult:
        ...

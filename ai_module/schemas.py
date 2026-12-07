"""Strict schemas for AI structured output validation (Pydantic with zero-dep stdlib fallback)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Literal

EmotionType = Literal["neutral", "confident", "amused", "annoyed", "shocked", "defeated"]
StrategyClass = Literal[
    "data_evidence",
    "empathy_pivot",
    "firm_boundary",
    "reverse_question",
    "witty_defuse",
    "emotional_outburst",
    "weak_concession",
    "evasive_filler",
]

VALID_EMOTIONS = {"neutral", "confident", "amused", "annoyed", "shocked", "defeated"}
VALID_STRATEGIES = {
    "data_evidence",
    "empathy_pivot",
    "firm_boundary",
    "reverse_question",
    "witty_defuse",
    "emotional_outburst",
    "weak_concession",
    "evasive_filler",
}

try:
    from pydantic import BaseModel, Field, ValidationError

    class TurnEvaluationOutput(BaseModel):
        opponent_reply: str = Field(..., min_length=6, max_length=420)
        emotion: EmotionType = "neutral"
        strategy_classification: StrategyClass = "data_evidence"
        strategy_label_cn: str = Field(default="理性论证", max_length=24)
        argument_quality: int = Field(default=60, ge=0, le=100)
        is_critical_hit: bool = False
        is_evidence_effective: bool = False
        suggested_breakdown_delta: int = Field(default=10, ge=-15, le=35)
        suggested_stress_delta: int = Field(default=5, ge=-18, le=28)
        suggested_objective_delta: float = Field(default=0.0, ge=-25.0, le=40.0)
        tactical_feedback: str = Field(default="", max_length=140)
        opponent_tactic_used: str = Field(default="职场太极", max_length=32)

    class HighEQOption(BaseModel):
        style: str = Field(..., max_length=24)
        tactic: str = Field(..., max_length=32)
        text: str = Field(..., min_length=8, max_length=220)
        why: str = Field(..., max_length=100)

    class HighEQSuggestionsOutput(BaseModel):
        options: List[HighEQOption] = Field(..., min_length=3, max_length=3)

except ImportError:

    class ValidationError(ValueError):  # type: ignore[no-redef]
        pass

    @dataclass
    class TurnEvaluationOutput:  # type: ignore[no-redef]
        opponent_reply: str
        emotion: str = "neutral"
        strategy_classification: str = "data_evidence"
        strategy_label_cn: str = "理性论证"
        argument_quality: int = 60
        is_critical_hit: bool = False
        is_evidence_effective: bool = False
        suggested_breakdown_delta: int = 10
        suggested_stress_delta: int = 5
        suggested_objective_delta: float = 0.0
        tactical_feedback: str = ""
        opponent_tactic_used: str = "职场太极"

        @classmethod
        def model_validate(cls, data: Dict[str, Any]) -> "TurnEvaluationOutput":
            if not isinstance(data, dict):
                raise ValidationError("Expected dict")
            reply = str(data.get("opponent_reply", "")).strip()
            if len(reply) < 6:
                raise ValidationError("opponent_reply too short")
            emotion = str(data.get("emotion", "neutral"))
            if emotion not in VALID_EMOTIONS:
                emotion = "neutral"
            strat = str(data.get("strategy_classification", "data_evidence"))
            if strat not in VALID_STRATEGIES:
                strat = "data_evidence"
            return cls(
                opponent_reply=reply[:420],
                emotion=emotion,
                strategy_classification=strat,
                strategy_label_cn=str(data.get("strategy_label_cn", "理性论证"))[:24],
                argument_quality=max(0, min(100, int(data.get("argument_quality", 60)))),
                is_critical_hit=bool(data.get("is_critical_hit", False)),
                is_evidence_effective=bool(data.get("is_evidence_effective", False)),
                suggested_breakdown_delta=max(-15, min(35, int(data.get("suggested_breakdown_delta", 10)))),
                suggested_stress_delta=max(-18, min(28, int(data.get("suggested_stress_delta", 5)))),
                suggested_objective_delta=max(-25.0, min(40.0, float(data.get("suggested_objective_delta", 0.0)))),
                tactical_feedback=str(data.get("tactical_feedback", ""))[:140],
                opponent_tactic_used=str(data.get("opponent_tactic_used", "职场太极"))[:32],
            )

        def model_dump(self) -> Dict[str, Any]:
            return asdict(self)

    @dataclass
    class HighEQOption:  # type: ignore[no-redef]
        style: str
        tactic: str
        text: str
        why: str

        def model_dump(self) -> Dict[str, Any]:
            return asdict(self)

    @dataclass
    class HighEQSuggestionsOutput:  # type: ignore[no-redef]
        options: List[HighEQOption]

        @classmethod
        def model_validate(cls, data: Dict[str, Any]) -> "HighEQSuggestionsOutput":
            raw_opts = data.get("options", []) if isinstance(data, dict) else []
            if not isinstance(raw_opts, list) or len(raw_opts) != 3:
                raise ValidationError("options must contain 3 items")
            parsed = [
                HighEQOption(
                    style=str(o.get("style", ""))[:24],
                    tactic=str(o.get("tactic", ""))[:32],
                    text=str(o.get("text", ""))[:220],
                    why=str(o.get("why", ""))[:100],
                )
                for o in raw_opts
            ]
            return cls(options=parsed)

        def model_dump(self) -> Dict[str, Any]:
            return {"options": [o.model_dump() for o in self.options]}

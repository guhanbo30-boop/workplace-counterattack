"""Strict Pydantic schemas for AI structured output validation."""

from __future__ import annotations

from typing import List, Literal
from pydantic import BaseModel, Field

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

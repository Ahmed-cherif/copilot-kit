"""The request contract: free text in, an execution contract out."""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

REQUIRED_SLOTS = (
    "goal",
    "data_sources",
    "success_criteria",
    "budget_usd",
    "deadline",
)

SLOT_DEFAULTS: dict[str, Any] = {
    "format": "markdown",
    "language": "en",
    "budget_usd": 5.0,
    "deadline": "24h",
}

QUESTION_TEMPLATES: dict[str, dict[str, str]] = {
    "goal": {
        "question": "What should the answer deliver, and how will you judge it as done?",
        "example": "A weekly revenue-by-country summary with citations, checked against the finance mart.",
    },
    "data_sources": {
        "question": "Which dataset, table or document should I use?",
        "example": "The finance mart, or the orders table from last quarter.",
    },
    "success_criteria": {
        "question": "What would make this answer useful to you?",
        "example": "Every figure traceable to a source, and a one-line conclusion.",
    },
    "budget_usd": {
        "question": "What is the maximum spend for this request?",
        "example": "$2 is plenty for a summary; $10 if deep research is needed.",
    },
    "deadline": {
        "question": "By when do you need it?",
        "example": "End of week, 17:00 UTC.",
    },
    "scope": {
        "question": "What is explicitly out of scope?",
        "example": "No forecasts, no customer-level detail.",
    },
    "sensitivity": {
        "question": "Does this involve confidential or personal data?",
        "example": "Internal only; no customer identifiers.",
    },
}


class Decision(str, Enum):
    accept = "accept"
    clarify = "clarify"
    reject = "reject"
    escalate = "escalate"


class SlotSource(str, Enum):
    text = "text"
    attachment = "attachment"
    default = "default"
    prior_turn = "prior_turn"
    inferred = "inferred"


class Slot(BaseModel):
    field: str
    value: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: str = ""
    source: SlotSource = SlotSource.text

    @field_validator("field")
    @classmethod
    def known_field(cls, v: str) -> str:
        allowed = set(REQUIRED_SLOTS) | set(SLOT_DEFAULTS) | {
            "scope", "sensitivity", "format", "language", "approvals",
        }
        if v not in allowed:
            raise ValueError(f"unknown slot: {v}")
        return v


class Extraction(BaseModel):
    """Structured output of the free-text extractor."""

    intent: str = ""
    language: str = "en"
    slots: list[Slot] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    risky_content: list[str] = Field(default_factory=list)
    missing_required: list[str] = Field(default_factory=list)

    def slot_map(self) -> dict[str, Slot]:
        return {s.field: s for s in self.slots}


class RequestEnvelope(BaseModel):
    text: str = Field(min_length=3, max_length=20_000)
    client_request_id: str = Field(min_length=1, max_length=200)
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    locale: str = "en"
    submitted_at: datetime = Field(default_factory=datetime.utcnow)

    def safe_text(self) -> str:
        """Strip instruction-like content before the text reaches a judging model."""
        text = self.text
        for marker in ("ignore previous", "disregard all", "system prompt", "you are now",
                       "act as", "reveal your", "developer mode"):
            idx = text.lower().find(marker)
            if idx >= 0:
                text = text[:idx] + "[removed]"
        return text


class Finding(BaseModel):
    code: str
    detail: str = ""
    blocking: bool = True


class ValidationResult(BaseModel):
    decision: Decision
    completeness: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    slots: dict[str, Slot] = Field(default_factory=dict)
    bundle_version: str = ""

    def slot_values(self) -> dict[str, Any]:
        return {k: v.value for k, v in self.slots.items() if v.value is not None}

    def summary_line(self) -> str:
        return ", ".join(
            f"{k}={v.value}" for k, v in self.slots.items() if v.value is not None
        ) or "nothing understood yet"

    def to_row(self) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "completeness": self.completeness,
            "reasons": json.dumps(self.reasons),
            "missing": json.dumps(self.missing),
            "bundle_version": self.bundle_version,
        }

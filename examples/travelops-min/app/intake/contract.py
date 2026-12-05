"""§5.6 — the execution contract."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.domain.models import Decision, Reason

REQUIRED_SLOTS = ("purpose", "destination", "start_date", "end_date",
                  "origin", "cost_centre", "traveller_id", "budget_ceiling")

SLOT_DEFAULTS = {"cabin_class": "economy", "advance_needed": "no", "insurance": "standard",
                 "flexibility": "fixed_dates", "preferred_supplier": "none",
                 "sensitivity": "internal", "companions": "0"}

CONFIDENCE_FLOOR = 0.55


class Slot(BaseModel):
    field: str
    value: str | None = None
    confidence: float = 0.0
    evidence: str = ""
    source: Literal["user", "attachment", "memory", "default", "system"] = "user"


class Finding(BaseModel):
    code: str
    detail: str
    blocking: bool = True
    severity: Literal["low", "medium", "high"] = "medium"


class Extraction(BaseModel):
    slots: list[Slot] = Field(default_factory=list)
    missing_required: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    risky_content: list[str] = Field(default_factory=list)

    def slot_map(self) -> dict[str, Slot]:
        return {s.field: s for s in self.slots if s.field}


class RequestEnvelope(BaseModel):
    tenant_id: str
    requester_id: str
    client_request_id: str
    text: str
    lang: str = "und"


class GateContext(BaseModel):
    tenant_id: str
    user_id: str
    role: str = "requester"
    grade: str = "G3"
    passport_cc: str = "TN"


class ValidationResult(BaseModel):
    decision: Decision
    completeness: float = 0.0
    reasons: list[Reason] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    slots: dict[str, Slot] = Field(default_factory=dict)
    derived: dict = Field(default_factory=dict)
    latency_ms: int = 0


class ClarificationQuestion(BaseModel):
    request_id: str
    round: int
    text: str
    fields: list[str]
    defaults: dict[str, str] = Field(default_factory=dict)

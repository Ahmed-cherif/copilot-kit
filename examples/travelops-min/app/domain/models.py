"""§5.1 — domain vocabulary. No I/O, no framework imports."""
from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    def __str__(self) -> str:          # py3.12 has StrEnum; this keeps 3.10+ working
        return str(self.value)


class Decision(StrEnum):
    ACCEPT = "accept"
    CLARIFY = "clarify"
    ESCALATE = "escalate"
    REJECT = "reject"


class RequestStatus(StrEnum):
    RECEIVED = "received"
    EXTRACTING = "extracting"
    NEEDS_INPUT = "needs_input"
    ANSWERED = "answered"
    ESCALATED = "escalated"
    ACCEPTED = "accepted"
    EXECUTING = "executing"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ExecutionStatus(StrEnum):
    QUEUED = "queued"
    PLANNING = "planning"
    FANNING_OUT = "fanning_out"
    SYNTHESISING = "synthesising"
    VERIFYING = "verifying"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Reason(StrEnum):
    COMPLETE = "complete"
    MISSING_REQUIRED = "missing_required"
    LOW_CONFIDENCE = "low_confidence"
    CONTRADICTION = "contradiction"
    OUT_OF_SCOPE = "out_of_scope"
    RISKY_CONTENT = "risky_content"
    SECRET_MATERIAL = "secret_material"
    LEAD_TIME_VIOLATION = "lead_time_violation"
    VISA_REQUIRED_FAST = "visa_required_fast"
    BUDGET_EXCEEDED = "budget_exceeded"
    ROLE_LIMIT = "role_limit"
    RISK_HIGH = "risk_high"
    EVIDENCE_FAILED = "evidence_failed"
    UPSTREAM_DOWN = "upstream_down"

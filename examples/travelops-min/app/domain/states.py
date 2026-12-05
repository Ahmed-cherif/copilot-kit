"""§5.2 — transitions are data; anything unlisted raises."""
from __future__ import annotations

from app.domain.models import ExecutionStatus as E, RequestStatus as R

REQUEST_TRANSITIONS = {
    R.RECEIVED:    {R.EXTRACTING, R.CANCELLED},
    R.EXTRACTING:  {R.ACCEPTED, R.NEEDS_INPUT, R.ESCALATED, R.REJECTED},
    R.NEEDS_INPUT: {R.ANSWERED, R.ESCALATED, R.CANCELLED},
    R.ANSWERED:    {R.EXTRACTING, R.CANCELLED},
    R.ESCALATED:   {R.ACCEPTED, R.REJECTED, R.CANCELLED},
    R.ACCEPTED:    {R.EXECUTING, R.CANCELLED},
    R.EXECUTING:   {R.COMPLETED, R.CANCELLED},
    R.COMPLETED:   set(), R.REJECTED: set(), R.CANCELLED: set(),
}

EXECUTION_TRANSITIONS = {
    E.QUEUED:       {E.PLANNING, E.FAILED, E.CANCELLED},
    E.PLANNING:     {E.FANNING_OUT, E.FAILED, E.CANCELLED},
    E.FANNING_OUT:  {E.SYNTHESISING, E.FAILED, E.CANCELLED},
    E.SYNTHESISING: {E.VERIFYING, E.FAILED, E.CANCELLED},
    E.VERIFYING:    {E.COMPLETED, E.NEEDS_REVIEW, E.FAILED},
    E.NEEDS_REVIEW: {E.COMPLETED, E.FAILED},
    E.COMPLETED: set(), E.FAILED: {E.QUEUED}, E.CANCELLED: set(),
}


class IllegalTransition(RuntimeError):
    def __init__(self, kind: str, src: str, dst: str) -> None:
        super().__init__(f"illegal {kind} transition {src} -> {dst}")
        self.kind, self.src, self.dst = kind, src, dst


def ensure_request(src: R, dst: R) -> None:
    if dst not in REQUEST_TRANSITIONS[src]:
        raise IllegalTransition("request", src.value, dst.value)


def ensure_execution(src: E, dst: E) -> None:
    if dst not in EXECUTION_TRANSITIONS[src]:
        raise IllegalTransition("execution", src.value, dst.value)

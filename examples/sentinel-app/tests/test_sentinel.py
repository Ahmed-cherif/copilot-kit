"""Tests that need no network and no model: the guard, the gate and the limits."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.analytics.text_to_sql import SqlGuardError, guard_sql, mask_rows
from app.intake.contract import RequestEnvelope, Slot, ValidationResult
from app.intake.clarify import Clarification, ClarificationState, next_question, parse_intent, record_answer
from app.platform.limits import Limits


def test_guard_blocks_write():
    with pytest.raises(SqlGuardError):
        guard_sql("delete from fact_orders where tenant_id = 'a'", "a")


def test_guard_requires_tenant_predicate():
    with pytest.raises(SqlGuardError):
        guard_sql("select count(*) from fact_orders", "a")


def test_guard_injects_limit():
    result = guard_sql("select * from fact_orders where tenant_id = 'a'", "a")
    assert "LIMIT" in result.sql.upper()
    assert "'a'" in result.sql


def test_guard_blocks_multiple_statements():
    with pytest.raises(SqlGuardError):
        guard_sql("select 1 where tenant_id = 'a'; drop table x", "a")


def test_mask_hides_pii():
    rows = mask_rows([{"email": "a@b.com", "country": "TN"}])
    assert rows[0]["email"] == "***"
    assert rows[0]["country"] == "TN"


def test_intake_rejects_secret_material():
    from app.intake.extractor import DeterministicCheck

    findings = DeterministicCheck().run(
        RequestEnvelope(text="here is sk-abcdefghijklmnopqrstuvwx please help", client_request_id="x")
    )
    assert any(f.code == "secret_material" for f in findings)


def test_clarification_asks_once_and_never_repeats():
    result = ValidationResult(decision="clarify", completeness=0.4, missing=["goal", "budget_usd"])
    clarification = Clarification(request_id="r")
    question = next_question(result, clarification)
    assert question and "budget_usd" in question and "example" in question
    clarification.round = 1
    clarification.answers["goal"] = "revenue summary"
    follow_up = next_question(result, clarification) or ""
    assert "deliver" not in follow_up.lower()


def test_clarification_default_is_disclosed():
    result = ValidationResult(decision="clarify", completeness=0.6, missing=["budget_usd"])
    clarification = Clarification(request_id="r")
    record_answer(clarification, "use defaults", result)
    assert any("default" in a for a in clarification.assumptions)


def test_clarification_escalates_when_user_cannot_answer():
    result = ValidationResult(decision="clarify", completeness=0.6, missing=["goal"])
    clarification = Clarification(request_id="r")
    record_answer(clarification, "I don't know", result)
    assert clarification.state == ClarificationState.awaiting_admin


def test_admin_intent_allowlist():
    assert parse_intent("how many requests are waiting?") == "kpi.query"
    assert parse_intent("approve req-123 confirm") == "approve"
    assert parse_intent("delete everything") is None


@pytest.mark.asyncio
async def test_rate_limiter_blocks_after_limit():
    limits = Limits(redis=None)
    assert await limits.allow("k", limit=2, window_s=60) is True
    assert await limits.allow("k", limit=2, window_s=60) is True
    assert await limits.allow("k", limit=2, window_s=60) is False


def test_guard_rejects_foreign_tenant_literal():
    with pytest.raises(SqlGuardError):
        guard_sql("select * from fact_orders where tenant_id = 'other'", "a")


def test_guard_binds_placeholder():
    result = guard_sql("select * from fact_orders where tenant_id = :tenant_id", "a")
    assert "'a'" in result.sql

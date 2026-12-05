import pytest

from app.analytics.metrics import METRICS
from app.analytics.text_to_sql import TextToSQL


def tts():
    return TextToSQL(model=None)


def test_template_compiles_for_every_metric():
    t = tts()
    from app.analytics.text_to_sql import QueryPlan
    for name in METRICS:
        sql, params = t.compile(QueryPlan(metric=name), ctx=None)
        t.guard(sql)
        assert "tenant_id" in sql.lower()


def test_limit_is_clamped():
    from app.analytics.text_to_sql import QueryPlan
    plan = QueryPlan.model_construct(metric="pending_validations", days=7, filters={}, limit=9999, rationale="")
    sql, _ = tts().compile(plan, ctx=None)
    assert " limit 200" in sql.lower()


def test_unknown_metric_rejected():
    from app.analytics.text_to_sql import QueryPlan
    with pytest.raises(ValueError):
        tts().compile(QueryPlan(metric="drop_everything"), ctx=None)


def test_filter_not_allowed():
    from app.analytics.text_to_sql import QueryPlan
    with pytest.raises(ValueError):
        tts().compile(QueryPlan(metric="gate_funnel", filters={"sql": "1=1"}), ctx=None)


@pytest.mark.parametrize("sql", [
    "update requests set status = 'completed' where tenant_id = 'x' limit 1",
    "select * from requests",
    "select passport_no from users where tenant_id = 'x' limit 1",
    "delete from requests where tenant_id = 'x' limit 1",
])
def test_guard_rejects_dangerous_sql(sql):
    with pytest.raises((PermissionError, ValueError)):
        tts().guard(sql)

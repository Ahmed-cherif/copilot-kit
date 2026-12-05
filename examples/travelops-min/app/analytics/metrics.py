"""§10.1 — the metric layer: the security boundary and the accuracy trick."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Metric:
    name: str
    question: str
    sql: str
    columns: tuple[str, ...]
    filters: tuple[str, ...] = ()
    max_rows: int = 200


METRICS: dict[str, Metric] = {}


def register(m: Metric) -> Metric:
    METRICS[m.name] = m
    return m


register(Metric(
    name="pending_validations",
    question="how many requests are waiting for me to validate",
    sql="""select r.id, r.requester_id, r.status,
       extract(epoch from (now() - r.created_at))::int as waiting_seconds
from requests r
where r.tenant_id = $1 and r.status in ('needs_input','escalated','accepted') {where}
order by waiting_seconds desc limit {limit}""",
    columns=("id", "requester_id", "status", "waiting_seconds"),
    filters=("status", "requester_id")))

register(Metric(
    name="gate_funnel",
    question="how many requests were accepted, clarified, escalated or rejected",
    sql="""select v.decision, count(*) as requests, round(avg(v.completeness)::numeric, 3) as avg_c
from validations v join requests r on r.id = v.request_id
where r.tenant_id = $1 and v.created_at >= now() - interval '{days} days' {where}
group by v.decision order by requests desc limit {limit}""",
    columns=("decision", "requests", "avg_c"), filters=("decision",)))

register(Metric(
    name="cost_by_agent",
    question="where is the money going, per agent",
    sql="""select agent, sum(input_tokens) as tokens_in, round(sum(estimated_cost)::numeric, 6) as usd
from usage_ledger where tenant_id = $1 and created_at >= now() - interval '{days} days' {where}
group by agent order by usd desc limit {limit}""",
    columns=("agent", "tokens_in", "usd")))

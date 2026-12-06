"""KPI rollups, queue counts and the admin question answerer."""

from __future__ import annotations

import json
import re
from typing import Any

QUEUE_COUNTS_SQL = """
select status, count(*) as n,
       count(*) filter (where created_at < now() - interval '1 hour') as stale
from requests
where tenant_id = $1
group by status
"""

KPI_ROLLUP_SQL = """
insert into kpi_daily (day, tenant_id, requests, accepted, completed, escalations,
                       tokens, cost_usd, co2e_g)
select date_trunc('day', r.created_at) as day,
       r.tenant_id,
       count(*) as requests,
       count(*) filter (where r.status in ('accepted','completed')) as accepted,
       count(*) filter (where r.status = 'completed') as completed,
       count(*) filter (where r.status = 'escalated') as escalations,
       coalesce(sum(l.input_tokens + l.output_tokens), 0) as tokens,
       coalesce(sum(l.estimated_cost), 0) as cost_usd,
       coalesce(sum(l.co2e_g), 0) as co2e_g
from requests r
left join usage_ledger l on l.request_id = r.id
where r.created_at >= now() - interval '90 days'
group by 1, 2
on conflict (day, tenant_id) do update set
  requests = excluded.requests,
  accepted = excluded.accepted,
  completed = excluded.completed,
  escalations = excluded.escalations,
  tokens = excluded.tokens,
  cost_usd = excluded.cost_usd,
  co2e_g = excluded.co2e_g;
"""

KPI_BY_TENANT_SQL = """
select r.tenant_id,
       count(*) as requests,
       count(*) filter (where r.status = 'completed') as completed,
       coalesce(sum(l.estimated_cost), 0) as cost_usd,
       coalesce(sum(l.input_tokens + l.output_tokens), 0) as tokens
from requests r
left join usage_ledger l on l.request_id = r.id
where r.created_at >= $2::date
group by 1
order by cost_usd desc
"""

QUESTIONS: dict[str, str] = {
    "waiting": "select count(*) from requests where tenant_id = $1 and status in "
               "('received','clarifying','escalated')",
    "running": "select count(*) from requests where tenant_id = $1 and status = 'running'",
    "completed": "select count(*) from requests where tenant_id = $1 and status = 'completed'",
    "escalated": "select count(*) from requests where tenant_id = $1 and status = 'escalated'",
    "cost": "select coalesce(sum(estimated_cost), 0) from usage_ledger l "
            "join requests r on r.id = l.request_id where r.tenant_id = $1",
    "tokens": "select coalesce(sum(input_tokens + output_tokens), 0) from usage_ledger l "
              "join requests r on r.id = l.request_id where r.tenant_id = $1",
}


class KPIs:
    def __init__(self, repo: Any) -> None:
        self.repo = repo

    async def queues(self, tenant: str) -> dict[str, int]:
        rows = await self.repo.fetch(QUEUE_COUNTS_SQL, tenant)
        if not rows:
            return {"received": 0, "clarifying": 0, "escalated": 0, "running": 0, "completed": 0}
        return {row["status"]: row["n"] for row in rows}

    async def rollup(self) -> int:
        await self.repo.execute(KPI_ROLLUP_SQL)
        return 1

    async def by_tenant(self, since: str = "now() - interval '7 days'") -> list[dict[str, Any]]:
        return await self.repo.fetch(KPI_BY_TENANT_SQL, "all", since)

    async def answer(self, question: str, ctx: Any) -> str:
        """Answer an admin's question with a parameterised read. Never free-form SQL."""
        text = (question or "").lower()
        tenant = getattr(ctx, "tenant", "all")
        if "waiting" in text or "pending" in text:
            rows = await self.repo.fetch(QUESTIONS["waiting"], tenant)
        elif "running" in text:
            rows = await self.repo.fetch(QUESTIONS["running"], tenant)
        elif "escalated" in text:
            rows = await self.repo.fetch(QUESTIONS["escalated"], tenant)
        elif "cost" in text:
            rows = await self.repo.fetch(QUESTIONS["cost"], tenant)
        elif "token" in text:
            rows = await self.repo.fetch(QUESTIONS["tokens"], tenant)
        elif "tenant" in text:
            rows = await self.by_tenant()
        elif re.search(r"\b(kpi|queue|status)\b", text):
            return json.dumps(await self.queues(tenant), default=str)
        else:
            return ("I can answer: waiting, running, completed, escalated, cost, tokens, "
                    "or per-tenant KPIs.")
        if not rows:
            return "0"
        value = list(rows[0].values())[0]
        if isinstance(value, (int, float)):
            return str(value)
        return json.dumps(rows, default=str)


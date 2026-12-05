"""§10.2 — NL -> plan -> template SQL. The model never writes a query."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from pydantic import BaseModel, Field

from app.analytics.metrics import METRICS, Metric

MAX_LIMIT = 200


class QueryPlan(BaseModel):
    metric: str
    days: int = Field(default=7, ge=1, le=365)
    filters: dict[str, str] = Field(default_factory=dict)
    limit: int = Field(default=50, ge=1, le=MAX_LIMIT)
    rationale: str = ""


class TextToSQL:
    def __init__(self, model, db=None, row_cap: int = MAX_LIMIT) -> None:
        self.model = model
        self.db = db
        self.row_cap = row_cap

    async def plan(self, question: str, ctx) -> QueryPlan:
        catalogue = "\n".join(f"- {m.name}: {m.question}" for m in METRICS.values())
        structured = self.model.with_structured_output(QueryPlan)
        try:
            return await structured.ainvoke([("human", f"{catalogue}\n\nQ: {question}")])
        except Exception:  # noqa: BLE001
            return QueryPlan(metric="__none__", rationale="planner_unavailable")

    def compile(self, plan: QueryPlan, ctx) -> tuple[str, list]:
        if plan.metric not in METRICS:
            raise ValueError("unknown_metric")
        metric: Metric = METRICS[plan.metric]
        where, params = "", []
        for i, (column, raw) in enumerate(plan.filters.items()):
            if column not in metric.filters:
                raise ValueError(f"filter_not_allowed:{column}")
            where += f" and r.{column} = ${len(params) + 2}"
            params.append(str(raw)[:120])
        limit = min(plan.limit, self.row_cap, metric.max_rows)
        return metric.sql.format(where=where, limit=limit, days=int(plan.days)), params

    def guard(self, sql: str) -> None:
        try:
            tree = sqlglot.parse_one(sql, read="postgres")
        except Exception as exc:  # noqa: BLE001
            raise ValueError("unparseable_sql") from exc
        if not isinstance(tree, exp.Select):
            raise PermissionError("not_a_select")
        for node in tree.walk():
            if isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Alter)):
                raise PermissionError(f"prohibited_statement:{type(node).__name__}")
        lowered = sql.lower()
        if "tenant_id" not in lowered:
            raise PermissionError("missing_tenant_predicate")
        if " limit " not in lowered:
            raise PermissionError("missing_limit")
        for column in ("passport_no", "password_hash", "iban", "card_number"):
            if column in lowered:
                raise PermissionError(f"sensitive_column:{column}")

    async def answer(self, question: str, ctx) -> dict:
        plan = await self.plan(question, ctx)
        if plan.metric == "__none__":
            return {"ok": False, "kind": "unsupported"}
        sql, params = self.compile(plan, ctx)
        self.guard(sql)
        return {"ok": True, "metric": plan.metric, "sql": sql, "params": params}

"""Text-to-SQL: metric layer, AST guard, read-only execution, result masking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import sqlglot
from sqlglot import exp

FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter,
    exp.Command, exp.Copy, exp.Merge, exp.Grant,
)

METRICS: dict[str, dict[str, Any]] = {
    "revenue": {
        "definition": "net recognised amount after refunds, in reporting currency",
        "grain": "order day",
        "dimensions": ["country", "channel", "category"],
        "source": "fact_orders",
        "sql": """
            select date_trunc('day', ordered_at) as day,
                   country,
                   sum(gross_amount - refund_amount) as revenue
            from fact_orders
            where tenant_id = :tenant_id
            group by 1, 2
        """,
    },
    "active_users": {
        "definition": "distinct users with at least one qualified event",
        "grain": "day",
        "dimensions": ["plan", "country"],
        "source": "fact_events",
        "sql": """
            select date_trunc('day', occurred_at) as day,
                   plan,
                   count(distinct user_id) as active_users
            from fact_events
            where tenant_id = :tenant_id
            group by 1, 2
        """,
    },
    "sla_breach": {
        "definition": "requests exceeding the target, maintenance excluded",
        "grain": "request",
        "dimensions": ["priority", "team"],
        "source": "fact_requests",
        "sql": """
            select date_trunc('day', created_at) as day,
                   priority,
                   count(*) as sla_breach
            from fact_requests
            where tenant_id = :tenant_id and breached and not maintenance
            group by 1, 2
        """,
    },
}

PII_COLUMNS = {"email", "full_name", "phone", "national_id", "address"}


class SqlGuardError(ValueError):
    pass


@dataclass
class GuardResult:
    sql: str
    notes: list[str] = field(default_factory=list)


def guard_sql(sql: str, tenant_id: str, max_rows: int = 1000) -> GuardResult:
    """Parse the SQL as a tree and enforce the rules before it reaches the database."""
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except Exception as exc:  # noqa: BLE001
        raise SqlGuardError(f"unparsable_sql: {exc}") from exc
    if len(statements) != 1:
        raise SqlGuardError("multiple_statements")
    tree = statements[0]
    if tree is None or not isinstance(tree, exp.Select):
        raise SqlGuardError("not_select")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise SqlGuardError("forbidden_statement")
    columns = {c.name.lower() for c in tree.find_all(exp.Column)}
    if "tenant_id" not in columns:
        raise SqlGuardError("missing_tenant_predicate")
    joins = list(tree.find_all(exp.Join))
    if len(joins) > 6:
        raise SqlGuardError("too_many_joins")
    if tree.args.get("limit") is None:
        tree = tree.limit(max_rows)
    _assert_tenant_literal(tree, tenant_id)
    rendered = tree.sql(dialect="postgres")
    if tenant_id:
        literal = "'" + tenant_id.replace("'", "''") + "'"
        rendered = rendered.replace("%(tenant_id)s", literal).replace(":tenant_id", literal)
    return GuardResult(sql=rendered, notes=["limit_injected", "tenant_bound"])


def _assert_tenant_literal(tree: exp.Expression, tenant_id: str) -> None:
    """A hard-coded tenant different from the caller's is a leak, not a style issue."""
    for comparison in tree.find_all(exp.EQ):
        left, right = comparison.this, comparison.expression
        for column, value in ((left, right), (right, left)):
            if isinstance(column, exp.Column) and column.name.lower() == "tenant_id":
                if isinstance(value, exp.Literal) and value.is_string:
                    literal = value.this
                    if tenant_id and literal != tenant_id:
                        raise SqlGuardError("tenant_literal_mismatch")


def mask_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    masked = []
    for row in rows:
        clean = {}
        for key, value in row.items():
            if key.lower() in PII_COLUMNS and value is not None:
                clean[key] = "***"
            else:
                clean[key] = value
        masked.append(clean)
    return masked


class TextToSQL:
    """The analytics path used by the data specialist and the admin surface."""

    def __init__(self, model: Any, runner: Any, policy: Any | None = None,
                 max_rows: int = 1000, timeout_s: int = 15) -> None:
        self.model = model
        self.runner = runner
        self.policy = policy
        self.max_rows = max_rows
        self.timeout_s = timeout_s

    def metric_context(self, question: str) -> str:
        blocks = []
        for name, metric in METRICS.items():
            blocks.append(
                f"- {name}: {metric['definition']}; grain {metric['grain']}; "
                f"dimensions {metric['dimensions']}; source {metric['source']}"
            )
        return "\n".join(blocks)

    async def generate(self, question: str, tenant_id: str) -> dict[str, Any]:
        prompt = (
            "Write one read-only PostgreSQL SELECT for the metric layer below. "
            "Include a tenant_id predicate. Use only listed dimensions. "
            "If the metric is ambiguous, return no SQL and explain what is missing.\n\n"
            f"METRICS:\n{self.metric_context(question)}\n\nQUESTION: {question}\n"
        )
        result = await self.model.with_structured_output(self._schema()).ainvoke([("user", prompt)])
        sql = (result or {}).get("sql") if isinstance(result, dict) else None
        if not sql:
            return {"sql": None, "ambiguity": (result or {}).get("notes", "metric ambiguous")}
        guarded = guard_sql(sql, tenant_id, self.max_rows)
        return {"sql": guarded.sql, "notes": guarded.notes,
                "assumptions": (result or {}).get("assumptions", [])}

    async def run(self, sql: str, tenant_id: str, ctx: Any) -> list[dict[str, Any]]:
        guarded = guard_sql(sql, tenant_id, self.max_rows)
        if self.policy is not None:
            decision = await self.policy.decide(
                {
                    "actor": {"tenant": tenant_id, "role": getattr(ctx, "role", "analyst")},
                    "tenant": tenant_id,
                    "action": "sql.execute",
                    "args": {"sql": guarded.sql},
                    "resource": {"table": "analytics"},
                    "context": {},
                },
                point="sentinel/sql",
            )
            if not decision.allow:
                raise PermissionError(decision.reason)
        rows = await self.runner.fetch(guarded.sql, timeout_s=self.timeout_s, max_rows=self.max_rows)
        return mask_rows(rows)

    @staticmethod
    def _schema() -> dict[str, Any]:
        return {
            "name": "sql_plan",
            "description": "A SQL query with its assumptions",
            "schema": {
                "type": "object",
                "properties": {
                    "sql": {"type": "string"},
                    "assumptions": {"type": "array", "items": {"type": "string"}},
                    "notes": {"type": "string"},
                },
                "required": ["sql", "assumptions"],
            },
        }

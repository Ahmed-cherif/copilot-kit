"""Postgres access. The system of record; analytics never touches the primary."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from app.config import settings


class Repository:
    """Thin async repository over asyncpg with an in-memory fallback for local runs."""

    def __init__(self, dsn: str | None = None) -> None:
        self.dsn = dsn or settings().database_url
        self.pool: Any | None = None
        self._rows: dict[str, dict[str, Any]] = {}

    async def connect(self) -> None:
        try:
            import asyncpg
        except ImportError:
            return
        try:
            self.pool = await asyncpg.create_pool(self.dsn, min_size=2, max_size=10)
        except Exception:  # noqa: BLE001 - local fallback
            self.pool = None

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()

    async def fetch(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        if self.pool is None:
            return []
        rows = await self.pool.fetch(sql, *args)
        return [dict(row) for row in rows]

    async def execute(self, sql: str, *args: Any) -> Any:
        if self.pool is None:
            return None
        return await self.pool.execute(sql, *args)

    # ------------------------------------------------------------ requests
    async def create_request(self, tenant: str, requester: str, client_request_id: str,
                              text: str, slots: dict[str, Any] | None = None) -> str:
        request_id = str(uuid.uuid4())
        if self.pool is None:
            self._rows[request_id] = {
                "id": request_id, "tenant_id": tenant, "requester_id": requester,
                "client_request_id": client_request_id, "text": text,
                "slots": slots or {}, "status": "received",
                "created_at": datetime.utcnow(),
            }
            return request_id
        await self.execute(
            "insert into requests (id, tenant_id, requester_id, client_request_id, text, slots) "
            "values ($1,$2,$3,$4,$5,$6::jsonb)",
            uuid.UUID(request_id), tenant, requester, client_request_id, text,
            json.dumps(slots or {}),
        )
        return request_id

    async def get_request(self, request_id: str) -> dict[str, Any] | None:
        if self.pool is None:
            return self._rows.get(request_id)
        rows = await self.fetch("select * from requests where id = $1", uuid.UUID(request_id))
        return rows[0] if rows else None

    async def set_request_status(self, request_id: str, status: str) -> None:
        if self.pool is None:
            if request_id in self._rows:
                self._rows[request_id]["status"] = status
            return
        await self.execute("update requests set status = $2 where id = $1",
                           uuid.UUID(request_id), status)

    async def write_validation(self, request_id: str, row: dict[str, Any]) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into validations (request_id, decision, completeness, reasons, missing, "
            "bundle_version) values ($1,$2,$3,$4::jsonb,$5::jsonb,$6)",
            uuid.UUID(request_id), row["decision"], row["completeness"],
            row["reasons"], row["missing"], row.get("bundle_version"),
        )

    async def write_clarification(self, request_id: str, row: dict[str, Any]) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into clarifications (request_id, round, question, answer, state, expires_at) "
            "values ($1,$2,$3,$4::jsonb,$5,$6)",
            uuid.UUID(request_id), row["round"], row["question"], row["answer"],
            row["state"], row.get("expires_at"),
        )

    async def write_tool_call(self, execution_id: str | None, tool: str, allowed: bool,
                              reason: str | None, duration_ms: int | None = 0,
                              server_id: str | None = None) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into tool_calls (execution_id, tool, server_id, allowed, reason, duration_ms) "
            "values ($1,$2,$3,$4,$5,$6)",
            uuid.UUID(execution_id) if execution_id else None, tool, server_id,
            allowed, reason, duration_ms,
        )

    async def write_policy_decision(self, point: str, tenant: str | None, actor: str | None,
                                    allow: bool, reason: str, bundle_version: str,
                                    input_hash: str) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into policy_decisions (point, tenant_id, actor, allow, reason, "
            "bundle_version, input_hash) values ($1,$2,$3,$4,$5,$6,$7)",
            point, tenant, actor, allow, reason, bundle_version, input_hash,
        )

    async def write_usage(self, execution_id: str, request_id: str | None, agent: str | None,
                          model_provider: str, model_name: str, input_tokens: int,
                          output_tokens: int, cached_tokens: int, cost_usd: float,
                          pricing_version: str, co2e_g: float, co2_method_version: str) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into usage_ledger (execution_id, request_id, agent, model_provider, "
            "model_name, input_tokens, output_tokens, cached_tokens, estimated_cost, "
            "pricing_version, co2e_g, co2_method_version) "
            "values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
            uuid.UUID(execution_id) if execution_id else None,
            uuid.UUID(request_id) if request_id else None, agent, model_provider, model_name,
            input_tokens, output_tokens, cached_tokens, cost_usd, pricing_version,
            co2e_g, co2_method_version,
        )

    async def write_event(self, event: dict[str, Any]) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into events (execution_id, sequence, event_type, node_id, data) "
            "values ($1,$2,$3,$4,$5::jsonb)",
            uuid.UUID(event["execution_id"]), event["sequence"], event["event_type"],
            event.get("node_id"), json.dumps(event.get("data", {}), default=str),
        )

    async def read_after(self, execution_id: str, sequence: int) -> list[dict[str, Any]]:
        rows = await self.fetch(
            "select * from events where execution_id = $1 and sequence > $2 order by sequence",
            uuid.UUID(execution_id), sequence,
        )
        for row in rows:
            row["data"] = json.loads(row["data"]) if isinstance(row["data"], str) else row["data"]
        return rows

    async def write_admin_action(self, actor_id: str, intent: str, target_id: str | None,
                                 payload: dict[str, Any], confirmed: bool) -> None:
        if self.pool is None:
            return
        await self.execute(
            "insert into admin_actions (actor_id, intent, target_id, payload, confirmed) "
            "values ($1,$2,$3,$4::jsonb,$5)",
            actor_id, intent, uuid.UUID(target_id) if target_id else None,
            json.dumps(payload, default=str), confirmed,
        )

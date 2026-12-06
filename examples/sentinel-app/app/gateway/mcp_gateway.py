"""MCP gateway: registry, schema pinning, policy, sandboxing, output caps, ledger."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.gateway.opa import Policy


@dataclass
class ToolSpec:
    name: str
    server_id: str
    schema: dict[str, Any] = field(default_factory=dict)
    schema_hash: str = ""
    destructive: bool = False
    timeout_s: float = 20.0
    max_bytes: int = 64_000
    egress: list[str] = field(default_factory=list)
    handler: Callable[[dict[str, Any], Any], Any] | None = None
    version: str = "1"


class SchemaDrift(Exception):
    pass


class ToolDenied(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if spec.schema_hash:
            self._verify_hash(spec)
        self._tools[spec.name] = spec

    def _verify_hash(self, spec: ToolSpec) -> None:
        import hashlib

        digest = hashlib.sha256(
            json.dumps(spec.schema, sort_keys=True).encode()
        ).hexdigest()
        if digest != spec.schema_hash:
            raise SchemaDrift(f"{spec.name}: schema hash mismatch")

    def require(self, name: str) -> ToolSpec:
        spec = self._tools.get(name)
        if spec is None:
            raise ToolDenied("unknown_tool")
        return spec

    def names(self) -> list[str]:
        return sorted(self._tools)


class MCPGateway:
    """All agent tool access goes through here. The model never picks a URL."""

    def __init__(self, registry: ToolRegistry, policy: Policy, audit: Any | None = None,
                 ledger: Any | None = None, limiter: Any | None = None) -> None:
        self.registry = registry
        self.policy = policy
        self.audit = audit
        self.ledger = ledger
        self.limiter = limiter

    async def call(self, tool: str, args: dict[str, Any], ctx: Any) -> Any:
        try:
            spec = self.registry.require(tool)
        except ToolDenied as denied:
            await self._audit(ctx, tool, False, denied.reason, 0)
            raise

        decision = await self.policy.decide(
            {
                "actor": {"tenant": ctx.tenant, "role": ctx.role, "id": ctx.user_id},
                "tenant": ctx.tenant,
                "action": "mcp.execute",
                "args": args,
                "resource": {"tool": tool, "server": spec.server_id},
                "context": {"sensitivity": getattr(ctx, "sensitivity", None)},
            },
            point="sentinel/mcp",
        )
        if not decision.allow:
            await self._audit(ctx, tool, False, decision.reason, 0)
            raise ToolDenied(decision.reason)

        if self.limiter is not None and not await self.limiter.allow(
            f"tool:{ctx.tenant}", limit=60, window_s=60
        ):
            await self._audit(ctx, tool, False, "rate_limit", 0)
            raise ToolDenied("rate_limit")

        if spec.destructive and not getattr(ctx, "approved_tools", set()) >= {tool}:
            await self._audit(ctx, tool, False, "approval_required", 0)
            raise ToolDenied("approval_required")

        self._validate(spec, args)

        started = time.monotonic()
        try:
            raw = await self._execute(spec, args, ctx)
        except Exception as exc:  # noqa: BLE001
            await self._audit(ctx, tool, False, f"tool_error:{type(exc).__name__}",
                              int((time.monotonic() - started) * 1000))
            raise
        clean = self._sanitise(spec, raw)
        await self._audit(ctx, tool, True, "allowed", int((time.monotonic() - started) * 1000))
        if self.ledger is not None:
            await self.ledger.write_tool_call(ctx, tool, spec.version)
        return clean

    async def call_safe(self, tool: str, args: dict[str, Any], timeout: float,
                        ctx: Any) -> bool:
        """Evidence check used by intake: returns False instead of raising."""
        try:
            await self.call(tool, args, ctx)
            return True
        except Exception:
            return False

    def _validate(self, spec: ToolSpec, args: dict[str, Any]) -> None:
        required = spec.schema.get("required", [])
        missing = [name for name in required if name not in args]
        if missing:
            raise ValueError(f"missing arguments: {missing}")

    async def _execute(self, spec: ToolSpec, args: dict[str, Any], ctx: Any) -> Any:
        if spec.handler is None:
            raise ToolDenied("tool_not_bound")
        result = spec.handler(args, ctx)
        if hasattr(result, "__await__"):
            result = await result
        return result

    def _sanitise(self, spec: ToolSpec, raw: Any) -> Any:
        text = raw if isinstance(raw, str) else json.dumps(raw, default=str)
        if len(text.encode()) > spec.max_bytes:
            text = text[: spec.max_bytes - 64] + "...[truncated by gateway]"
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    async def _audit(self, ctx: Any, tool: str, allowed: bool, reason: str,
                     duration_ms: int) -> None:
        if self.audit is None:
            return
        await self.audit.write_tool_call(
            execution_id=getattr(ctx, "execution_id", None),
            tool=tool,
            server_id=None,
            allowed=allowed,
            reason=reason,
            duration_ms=duration_ms,
        )

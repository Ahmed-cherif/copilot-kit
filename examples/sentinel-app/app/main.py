"""FastAPI edge: intake, execution, clarification, admin surface, health."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.analytics.kpis import KPIs
from app.config import init_tracing, settings
from app.gateway.mcp_gateway import MCPGateway, ToolDenied, ToolRegistry
from app.gateway.opa import Policy
from app.intake.clarify import (
    AdminCommandResult,
    Clarification,
    ClarificationState,
    escalation_packet,
    handle_admin_command,
    next_question,
    record_answer,
)
from app.intake.contract import RequestEnvelope, ValidationResult
from app.intake.extractor import validate_request
from app.platform.db import Repository
from app.platform.events import EventLog
from app.platform.limits import Limits


@dataclass
class Context:
    tenant: str = "demo"
    role: str = "analyst"
    user_id: str = "local"
    execution_id: str | None = None
    approved_tools: set[str] = field(default_factory=set)
    sensitivity: str | None = None


async def authenticate(x_tenant: str = "demo", x_role: str = "analyst",
                       x_user: str = "local") -> Context:
    """Replace with OIDC/JWT verification in production; keep the tenant claim server-side."""
    return Context(tenant=x_tenant, role=x_role, user_id=x_user)


class Service:
    def __init__(self) -> None:
        self.cfg = settings()
        self.repo = Repository()
        self.limits = Limits()
        self.events = EventLog(writer=self.repo)
        self.policy = Policy(self.cfg.opa_url, package="sentinel/intake",
                             audit=self.repo, bundle_version=self.cfg.opa_bundle_version)
        self.registry = ToolRegistry()
        self.gateway = MCPGateway(self.registry, self.policy, audit=self.repo)
        self.kpis = KPIs(self.repo)
        self.model: Any | None = None
        self.clarifications: dict[str, Clarification] = {}

    async def startup(self) -> None:
        init_tracing()
        await self.repo.connect()
        try:
            from langchain.chat_models import init_chat_model

            self.model = init_chat_model(self.cfg.model, temperature=0)
        except Exception:  # noqa: BLE001 - the edge still serves without a model
            self.model = None

    async def shutdown(self) -> None:
        await self.repo.close()

    async def validate(self, env: RequestEnvelope) -> ValidationResult:
        if self.model is None:
            raise HTTPException(503, detail={"reason": "model_unavailable"})
        result = await validate_request(self.model, env, Context(), self.policy, self.gateway)
        await self.repo.write_validation(env.client_request_id, result.to_row())
        return result

    async def question(self, request_id: str, result: ValidationResult) -> str | None:
        clarification = self.clarifications.setdefault(request_id, Clarification(request_id=request_id))
        question = next_question(result, clarification, self.cfg.clarify_rounds)
        if question:
            clarification.questions.append(question)
            clarification.round += 1
        return question

    async def answer(self, request_id: str, answer: str, result: ValidationResult) -> ValidationResult:
        clarification = self.clarifications.setdefault(request_id, Clarification(request_id=request_id))
        return record_answer(clarification, answer, result)

    async def escalate(self, request_id: str, result: ValidationResult) -> dict[str, Any]:
        clarification = self.clarifications.setdefault(request_id, Clarification(request_id=request_id))
        clarification.state = ClarificationState.awaiting_admin
        packet = escalation_packet(request_id, RequestEnvelope(text="", client_request_id=request_id),
                                   result, clarification)
        clarification.packet = packet
        return packet


service = Service()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await service.startup()
    yield
    await service.shutdown()


app = FastAPI(title="Sentinel", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


class SubmitRequest(BaseModel):
    text: str = Field(min_length=3, max_length=20_000)
    client_request_id: str = Field(min_length=1, max_length=200)
    attachments: list[dict[str, Any]] = Field(default_factory=list)


class AnswerRequest(BaseModel):
    answer: str = ""


class AdminCommand(BaseModel):
    text: str


@app.post("/api/v1/requests")
async def submit(payload: SubmitRequest, ctx: Context = Depends(authenticate)):
    if not await service.limits.allow(f"submit:{ctx.tenant}", service.cfg.edge_rate_limit, 60):
        raise HTTPException(429, detail={"reason": "rate_limit", "retry_after": 60})
    if not await service.limits.claim_idempotency(ctx.tenant, payload.client_request_id):
        return {"status": "duplicate", "request_id": payload.client_request_id}
    env = RequestEnvelope(text=payload.text, client_request_id=payload.client_request_id,
                          attachments=payload.attachments)
    request_id = await service.repo.create_request(
        ctx.tenant, ctx.user_id, payload.client_request_id, payload.text
    )
    result = await service.validate(env)
    await service.repo.set_request_status(request_id, result.decision.value)
    response: dict[str, Any] = {
        "request_id": request_id,
        "decision": result.decision.value,
        "completeness": result.completeness,
        "understood": result.slot_values(),
        "missing": result.missing,
        "reasons": result.reasons,
    }
    if result.decision.value == "clarify":
        response["question"] = await service.question(request_id, result)
        response["state"] = "awaiting_user"
    elif result.decision.value == "escalate":
        response["packet"] = await service.escalate(request_id, result)
        response["state"] = "awaiting_admin"
    return response


@app.get("/api/v1/requests/{request_id}")
async def get_request(request_id: str, ctx: Context = Depends(authenticate)):
    row = await service.repo.get_request(request_id)
    if not row:
        raise HTTPException(404, detail={"reason": "not_found"})
    return {"request": dict(row)}


@app.post("/api/v1/requests/{request_id}/answer")
async def answer(request_id: str, payload: AnswerRequest, ctx: Context = Depends(authenticate)):
    clarification = service.clarifications.get(request_id)
    result = ValidationResult(decision=clarification and clarification.state == ClarificationState.ready
                              and "accept" or "clarify",  # type: ignore[arg-type]
                              completeness=0.5)
    result.missing = [name for name in (clarification.missing if clarification else [])]
    updated = await service.answer(request_id, payload.answer, result)
    return {"decision": updated.decision.value, "missing": updated.missing,
            "summary": updated.summary_line()}


@app.post("/api/v1/admin/command")
async def admin_command(payload: AdminCommand, ctx: Context = Depends(authenticate)):
    if ctx.role not in {"admin", "ops"}:
        raise HTTPException(403, detail={"reason": "not_admin"})
    result: AdminCommandResult = await handle_admin_command(payload.text, ctx, {
        "kpis": service.kpis,
        "intake": service,
    })
    await service.repo.write_admin_action(ctx.user_id, result.intent or "unknown", None,
                                          {"text": payload.text}, result.outcome == "ok")
    return {"intent": result.intent, "outcome": result.outcome, "detail": result.detail}


@app.get("/api/v1/admin/kpis")
async def admin_kpis(ctx: Context = Depends(authenticate)):
    if ctx.role not in {"admin", "ops", "exec"}:
        raise HTTPException(403, detail={"reason": "not_admin"})
    return {"queues": await service.kpis.queues(ctx.tenant),
            "by_tenant": await service.kpis.by_tenant()}


@app.get("/api/v1/executions/{execution_id}/events")
async def execution_events(execution_id: str, since: int = 0):
    return {"events": await service.events.since(execution_id, since)}


@app.websocket("/api/v1/executions/{execution_id}/stream")
async def execution_stream(websocket: WebSocket, execution_id: str, since: int = 0):
    await websocket.accept()
    for event in await service.events.since(execution_id, since):
        await websocket.send_json(event)
    await websocket.close()


@app.get("/health/live")
async def live():
    return {"status": "ok"}


@app.get("/health/ready")
async def ready():
    return {"status": "ready", "model": service.model is not None,
            "policy": service.cfg.opa_url}

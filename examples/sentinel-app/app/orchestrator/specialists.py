"""Specialist agents: bounded contracts, parallel execution, A2A delegation."""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.intake.contract import RequestEnvelope

SPECIALIST_CONTRACT = {
    "research": {
        "input": ["goal", "scope", "data_sources"],
        "output": ["findings", "artifacts", "citations", "cost_usd"],
        "tools": ["search_corpus", "web_search"],
        "refuse_when": ["no source available", "out of scope", "personal data requested"],
    },
    "data": {
        "input": ["goal", "data_sources", "success_criteria"],
        "output": ["rows", "sql", "chart", "cost_usd"],
        "tools": ["run_sql", "make_chart"],
        "refuse_when": ["metric ambiguous", "write attempted", "tenant mismatch"],
    },
    "policy": {
        "input": ["goal", "scope", "sensitivity"],
        "output": ["verdict", "findings", "obligations", "cost_usd"],
        "tools": ["policy_check", "classify_data"],
        "refuse_when": ["policy set unavailable", "jurisdiction unknown"],
    },
    "writer": {
        "input": ["goal", "findings", "citations"],
        "output": ["answer", "assumptions", "citations"],
        "tools": [],
        "refuse_when": ["no findings to cite"],
    },
}


@dataclass
class AgentResult:
    findings: list[str] = field(default_factory=list)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    cost_usd: float = 0.0
    answer: str = ""


class Specialist(Protocol):
    name: str

    def run(self, task: dict[str, Any], request: dict[str, Any], budget: float,
            gateway: Any, ctx: Any) -> AgentResult: ...


class ResearchAgent:
    name = "research"

    def run(self, task, request, budget, gateway, ctx) -> AgentResult:
        found = gateway.call("search_corpus", {"query": task["goal"]}, ctx)
        citations = []
        artifacts = []
        for item in (found or [])[:20]:
            citations.append(item.get("id", ""))
            artifacts.append({"kind": "document", "id": item.get("id"),
                              "title": item.get("title"), "score": item.get("score")})
        return AgentResult(findings=[f"{len(artifacts)} sources consulted"],
                           artifacts=artifacts, citations=citations)


class DataAgent:
    name = "data"

    def run(self, task, request, budget, gateway, ctx) -> AgentResult:
        rows = gateway.call("run_sql", {"question": task["goal"], "source": task.get("source")}, ctx)
        chart = gateway.call("make_chart", {"rows": rows, "title": task["goal"][:80]}, ctx)
        return AgentResult(findings=[f"{len(rows or [])} rows"], artifacts=[{"kind": "chart", "chart": chart}],
                           citations=[f"sql:{task.get('id')}"])


class PolicyAgent:
    name = "policy"

    def run(self, task, request, budget, gateway, ctx) -> AgentResult:
        verdict = gateway.call("policy_check", {"goal": task["goal"],
                                                "sensitivity": task.get("sensitivity")}, ctx)
        blocked = isinstance(verdict, dict) and verdict.get("allow") is False
        return AgentResult(findings=[f"verdict:{verdict}" if blocked else "verdict:allow"],
                           artifacts=[{"kind": "policy", "decision": verdict}])


class WriterAgent:
    name = "writer"

    def run(self, task, request, budget, gateway, ctx) -> AgentResult:
        findings = task.get("findings", [])
        return AgentResult(findings=["drafted from supplied findings"], answer="",
                           citations=task.get("citations", []))


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, Specialist] = {}

    def register(self, agent: Specialist) -> None:
        self._agents[agent.name] = agent

    def get(self, name: str) -> Specialist:
        if name not in self._agents:
            raise KeyError(f"unknown agent: {name}")
        return self._agents[name]


class Planner:
    """Turn the validated contract into parallel specialist tasks."""

    def __init__(self, registry: AgentRegistry, model: Any | None = None) -> None:
        self.registry = registry
        self.model = model

    def plan(self, slots: dict[str, Any], request: dict[str, Any]) -> list[dict[str, Any]]:
        goal = slots.get("goal", "")
        tasks = [
            {"id": str(uuid.uuid4()), "agent": "policy", "goal": goal,
             "sensitivity": slots.get("sensitivity")},
            {"id": str(uuid.uuid4()), "agent": "research", "goal": goal,
             "scope": slots.get("scope")},
        ]
        if slots.get("data_sources"):
            tasks.append({"id": str(uuid.uuid4()), "agent": "data", "goal": goal,
                          "source": slots.get("data_sources")})
        tasks.append({"id": str(uuid.uuid4()), "agent": "writer", "goal": goal,
                      "citations": [], "findings": []})
        return tasks


class A2ADelegator:
    """Delegate judgement to an external agent with attenuated authority."""

    def __init__(self, peer: dict[str, Any], token: str) -> None:
        self.peer = peer
        self.token = token

    async def delegate(self, task: dict[str, Any], deadline_s: int, budget_usd: float,
                       trace_id: str, scopes: list[str]) -> dict[str, Any]:
        import httpx

        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "message/send",
            "params": {
                "message": {
                    "role": "user",
                    "messageId": str(uuid.uuid4()),
                    "parts": [{"type": "text", "text": json.dumps(task)}],
                },
                "metadata": {
                    "deadline_seconds": deadline_s,
                    "max_cost_usd": budget_usd,
                    "trace_id": trace_id,
                    "scopes": scopes,
                },
            },
        }
        async with httpx.AsyncClient(timeout=deadline_s) as client:
            response = await client.post(
                self.peer["url"], json=payload,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            response.raise_for_status()
        result = response.json().get("result", {})
        return self._validate(result)

    def _validate(self, result: dict[str, Any]) -> dict[str, Any]:
        state = (result.get("status") or {}).get("state")
        artifacts = result.get("artifacts", []) or []
        if state not in {"completed", "working", "submitted", "input-required"}:
            raise ValueError(f"unexpected peer state: {state}")
        if len(json.dumps(artifacts, default=str)) > 200_000:
            raise ValueError("artifact_too_large")
        return {"state": state, "artifacts": artifacts, "task_id": result.get("id")}

    async def cancel(self, task_id: str) -> str:
        import httpx

        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                self.peer["url"],
                json={"jsonrpc": "2.0", "id": str(uuid.uuid4()),
                      "method": "tasks/cancel", "params": {"id": task_id}},
                headers={"Authorization": f"Bearer {self.token}"},
            )
        return (response.json().get("result", {}).get("status", {}) or {}).get("state", "unknown")

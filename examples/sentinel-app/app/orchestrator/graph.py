"""The session orchestrator: a durable LangGraph session with bounded parallel fan-out."""

from __future__ import annotations

import operator
import time
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt

from app.intake.contract import Decision


class SessionState(TypedDict, total=False):
    request: dict[str, Any]
    validation: dict[str, Any]
    plan: list[dict[str, Any]]
    artifacts: Annotated[list[dict[str, Any]], operator.add]
    findings: Annotated[list[str], operator.add]
    events: Annotated[list[dict[str, Any]], operator.add]
    budget_usd: float
    spent_usd: float
    deadline_at: float
    status: str
    depth: int
    thread_id: str


def _decision(state: SessionState) -> str:
    return (state.get("validation") or {}).get("decision", Decision.clarify.value)


def route_after_validation(state: SessionState) -> str:
    decision = _decision(state)
    if decision == Decision.accept.value:
        return "plan"
    if decision == Decision.clarify.value:
        return "clarify"
    if decision == Decision.escalate.value:
        return "escalate"
    return "rejected"


def validate_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    result = deps["intake"].validate(state["request"])
    return {
        "validation": {
            "decision": result.decision.value,
            "completeness": result.completeness,
            "missing": result.missing,
            "reasons": result.reasons,
            "slots": {k: v.value for k, v in result.slots.items() if v.value is not None},
        },
        "status": result.decision.value,
    }


def clarify_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    """Pause the session and wait for the user's answer. The checkpointer keeps it."""
    question = deps["intake"].question(state)
    if not question:
        return {"status": "ready"}
    answer = interrupt({"type": "clarification", "question": question})
    deps["intake"].answer(state["request"]["id"], answer)
    return {"status": "clarified"}


async def escalate_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    packet = deps["intake"].escalate(state["request"]["id"])
    notifier = deps.get("notifier")
    if notifier is not None:
        await notifier.notify_admin(packet)
    return {"status": "escalated", "events": [{"event_type": "approval.required",
                                               "data": {"packet": packet}}]}


def rejected_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    return {"status": "rejected"}


def plan_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    """Decompose into parallel specialist tasks, each with a slice of the budget."""
    plan = deps["planner"].plan(state["validation"].get("slots", {}), state["request"])
    return {"plan": plan, "status": "planned"}


def fan_out(state: SessionState):
    tasks = state.get("plan", [])
    if not tasks:
        return []
    slice_budget = state.get("budget_usd", 5.0) / len(tasks)
    return [
        Send("specialist", {"task": task, "budget": slice_budget,
                            "request": state["request"], "depth": state.get("depth", 0)})
        for task in tasks
    ]


def specialist_node(state: dict[str, Any], deps: dict[str, Any]) -> dict[str, Any]:
    task = state["task"]
    agent = deps["registry"].get(task["agent"])
    started = time.monotonic()
    try:
        result = agent.run(task, state["request"], budget=state.get("budget", 1.0),
                           gateway=deps["gateway"], ctx=deps["context"])
        artifact = {
            "agent": task["agent"],
            "task_id": task["id"],
            "findings": result.get("findings", []),
            "artifacts": result.get("artifacts", []),
            "citations": result.get("citations", []),
            "cost_usd": result.get("cost_usd", 0.0),
        }
    except Exception as exc:  # noqa: BLE001 - branch isolation
        artifact = {"agent": task["agent"], "task_id": task["id"], "error": str(exc)[:400],
                    "findings": [], "artifacts": [], "citations": []}
    artifact["duration_ms"] = int((time.monotonic() - started) * 1000)
    return {
        "artifacts": [artifact],
        "findings": [f"{artifact['agent']}:{artifact.get('error', 'ok')}"],
        "spent_usd": state.get("budget", 0.0) * 0.0,
        "events": [{"event_type": "node.completed", "node_id": task["agent"],
                    "data": {"task_id": task["id"]}}],
    }


def synthesise_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    answer = deps["synthesiser"].synthesise(state.get("artifacts", []),
                                             state["validation"].get("slots", {}))
    return {
        "artifacts": [{"agent": "synthesiser", "answer": answer}],
        "status": "synthesised",
        "events": [{"event_type": "node.completed", "node_id": "synthesiser", "data": {}}],
    }


def verify_node(state: SessionState, deps: dict[str, Any]) -> dict[str, Any]:
    ok = deps["verifier"].verify(state.get("artifacts", []))
    return {
        "status": "completed" if ok else "needs_review",
        "events": [{"event_type": "execution.completed" if ok else "approval.required",
                    "data": {"verified": ok}}],
    }


def build_graph(deps: dict[str, Any]):
    builder = StateGraph(SessionState)
    builder.add_node("validate", validate_node)
    builder.add_node("clarify", clarify_node)
    builder.add_node("escalate", escalate_node)
    builder.add_node("rejected", rejected_node)
    builder.add_node("plan", plan_node)
    builder.add_node("specialist", specialist_node)
    builder.add_node("synthesise", synthesise_node)
    builder.add_node("verify", verify_node)

    builder.add_edge(START, "validate")
    builder.add_conditional_edges("validate", route_after_validation, {
        "plan": "plan",
        "clarify": "clarify",
        "escalate": "escalate",
        "rejected": "rejected",
    })
    builder.add_edge("clarify", "plan")
    builder.add_edge("escalate", END)
    builder.add_edge("rejected", END)
    builder.add_conditional_edges("plan", fan_out, ["specialist"])
    builder.add_edge("specialist", "synthesise")
    builder.add_edge("synthesise", "verify")
    builder.add_edge("verify", END)

    checkpointer = deps.get("checkpointer")
    return builder.compile(checkpointer=checkpointer) if checkpointer else builder.compile()


def resume(graph: Any, thread_id: str, answer: Any) -> Any:
    return graph.invoke(Command(resume=answer),
                        config={"configurable": {"thread_id": thread_id}})

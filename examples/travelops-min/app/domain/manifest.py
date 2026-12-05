"""§37.2 — a domain is a manifest, not a fork. Validate it, then the engine runs it."""
from __future__ import annotations

import json

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

SlotType = Literal["string", "date", "money", "enum", "user", "country", "int"]


class SlotSpec(BaseModel):
    name: str
    type: SlotType
    required: bool = True
    question: str = ""
    example: str = ""
    default: str | None = None
    enum: list[str] = Field(default_factory=list)
    derived_by: str | None = None          # a rule id in the domain pack


class AgentSpec(BaseModel):
    name: str
    purpose: str
    tools: list[str] = Field(default_factory=list)
    weight: float = 1.0
    timeout_s: int = 10
    requires: list[str] = Field(default_factory=list)     # slots that must exist
    mandatory: bool = False


class PolicyRef(BaseModel):
    package: str
    entrypoint: str = "decision"
    point: str


class MetricSpec(BaseModel):
    name: str
    question: str
    sql: str
    columns: list[str]


class ApprovalStep(BaseModel):
    role: str
    above_tnd: float = 0.0
    when: str | None = None                # a rule id, e.g. "risk_high"


class Domain(BaseModel):
    id: str
    name: str
    version: str = "1.0.0"
    locale_default: str = "fr-TN"
    decision_vocabulary: list[str] = Field(default=["accept", "clarify", "escalate", "reject"])
    slots: list[SlotSpec]
    agents: list[AgentSpec]
    policies: list[PolicyRef]
    approval_chain: list[ApprovalStep]
    metrics: list[MetricSpec] = Field(default_factory=list)
    defaults_disclosed: dict[str, str] = Field(default_factory=dict)
    forbidden_topics: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check(self) -> "Domain":
        names = [s.name for s in self.slots]
        if len(names) != len(set(names)):
            raise ValueError("duplicate slot names")
        required = [s.name for s in self.slots if s.required]
        if not required:
            raise ValueError("a domain needs at least one required slot")
        if "purpose" not in names and "justification" not in names:
            raise ValueError("a domain needs a purpose or justification slot")
        agent_names = {a.name for a in self.agents}
        if not agent_names:
            raise ValueError("a domain needs at least one agent")
        for agent in self.agents:
            for dep in agent.requires:
                if dep not in names:
                    raise ValueError(f"agent {agent.name} requires unknown slot {dep}")
            if not agent.mandatory and not agent.requires:
                raise ValueError(f"optional agent {agent.name} must declare a slot trigger")
        for step in self.approval_chain:
            if step.role not in {"manager", "finance", "security", "travel_desk", "hr", "legal"}:
                raise ValueError(f"unknown approver role {step.role}")
        money = [s for s in self.slots if s.type == "money"]
        for step in self.approval_chain:
            if step.above_tnd > 0 and not money:
                raise ValueError("an amount threshold needs a money slot")
        return self

    # ------------------------------------------------------------------ helpers
    def required_slots(self) -> tuple[str, ...]:
        return tuple(s.name for s in self.slots if s.required)

    def defaults(self) -> dict[str, str]:
        return {s.name: s.default for s in self.slots if s.default is not None}

    def plans_for(self, present: set[str], derived: dict[str, Any]) -> list[dict[str, Any]]:
        """Which agents run, with weights, for this contract state."""
        chosen: list[AgentSpec] = []
        for agent in self.agents:
            if agent.mandatory or all(slot in present for slot in agent.requires):
                chosen.append(agent)
        weight_sum = sum(a.weight for a in chosen) or 1.0
        return [{"agent": a.name, "purpose": a.purpose, "tools": a.tools,
                 "timeout_s": a.timeout_s,
                 "share": round(a.weight / weight_sum, 4)} for a in chosen]

    def chain_for(self, amount_tnd: float, derived: dict[str, Any]) -> list[str]:
        out: list[str] = []
        for step in self.approval_chain:
            if step.above_tnd and amount_tnd < step.above_tnd:
                continue
            if step.when and not derived.get(step.when):
                continue
            out.append(step.role)
        return out or [self.approval_chain[0].role] if self.approval_chain else []


def load_domain(path: str | Path) -> Domain:
    return Domain(**json.loads(Path(path).read_text(encoding="utf-8")))


def validate_all(directory: str | Path) -> dict[str, Domain]:
    out: dict[str, Domain] = {}
    for p in sorted(Path(directory).glob("*.json")):
        domain = load_domain(p)
        if domain.id in out:
            raise ValueError(f"duplicate domain id {domain.id}")
        out[domain.id] = domain
    return out

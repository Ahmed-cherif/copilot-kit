"""§5.8 — the model proposes, the evidence rule disposes."""
from __future__ import annotations

import re

from pydantic import BaseModel, Field

from app.intake.contract import (CONFIDENCE_FLOOR, REQUIRED_SLOTS, SLOT_DEFAULTS, Extraction,
                                 Slot)


class ExtractionWire(BaseModel):
    slots: dict[str, dict] = Field(default_factory=dict)
    missing_required: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    risky_content: list[str] = Field(default_factory=list)


def _overlap(evidence: str, text: str) -> float:
    if not evidence:
        return 0.0
    ev, src = " ".join(evidence.lower().split()), " ".join(text.lower().split())
    if ev and ev in src:
        return 1.0
    tokens = [t for t in ev.split() if len(t) > 2]
    if not tokens:
        return 0.0
    return sum(1 for t in tokens if t in src) / len(tokens)


def enforce_evidence(extraction: Extraction, text: str, memory_lines: list[str] | None = None
                     ) -> Extraction:
    memory_lines = memory_lines or []
    kept, dropped = [], []
    for slot in extraction.slots:
        source_text = text if slot.source != "memory" else " \n".join(memory_lines + [text])
        score = _overlap(slot.evidence, source_text)
        if slot.evidence and score >= 0.6:
            slot.confidence = min(1.0, slot.confidence * (0.5 + 0.5 * score))
            kept.append(slot)
        else:
            dropped.append(slot.field)
    extraction.slots = kept
    missing = set(extraction.missing_required)
    missing.update(f for f in dropped if f in REQUIRED_SLOTS)
    extraction.missing_required = sorted(missing)
    return extraction


def to_extraction(wire: ExtractionWire, text: str) -> Extraction:
    extraction = Extraction(
        slots=[Slot(field=k, value=None if v.get("value") is None else str(v["value"])[:160],
                    confidence=float(v.get("confidence", 0.6)), evidence=str(v.get("evidence", "")),
                    source=str(v.get("source", "user")))
               for k, v in wire.slots.items()],
        missing_required=wire.missing_required, contradictions=wire.contradictions,
        out_of_scope=wire.out_of_scope, risky_content=wire.risky_content,
    )
    return enforce_evidence(extraction, text)


def apply_defaults(extraction: Extraction) -> tuple[dict[str, Slot], list[str]]:
    slots = extraction.slot_map()
    disclosed: list[str] = []
    for name, default in SLOT_DEFAULTS.items():
        if name not in slots or slots[name].value is None:
            slots[name] = Slot(field=name, value=default, confidence=1.0, source="default")
            disclosed.append(name)
    return slots, disclosed


async def extract(model, env, ctx, memory_lines: list[str] | None = None):
    structured = model.with_structured_output(ExtractionWire)
    wire = await structured.ainvoke([("human", env.text)])
    return to_extraction(wire, env.text)

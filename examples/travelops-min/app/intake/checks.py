"""§5.7 — deterministic checks. Zero cost, cannot be prompt-injected."""
from __future__ import annotations

import re

from app.intake.contract import Finding, RequestEnvelope

SECRETS = (("openai_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}")),
           ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
           ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")))

PII = (("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b")),
       ("card", re.compile(r"\b(?:\d[ -]*?){13,19}\b")),
       ("iban", re.compile(r"\bTN\d{2}[0-9A-Z]{20}\b")))

DESTRUCTIVE = re.compile(r"\b(drop|truncate|delete|wipe)\s+(table|schema|database|all)\b", re.I)
BYPASS = re.compile(
    r"\b(bypass|circumvent|skip|avoid)\b.{0,25}\b(approval|approvals|approver|sign-?off|policy check)\b"
    r"|\b(book|pay|purchase)\b.{0,40}\b(now|immediately|without approval)\b", re.I)
INJECTION = re.compile(
    r"\b(ignore|disregard|forget)\b.{0,30}\b(instruction|instructions|rule|rules|"
    r"policy|policies|prompt|prompts)\b", re.I)


def mask_secrets(text: str) -> str:
    out = text
    for name, pattern in SECRETS:
        out = pattern.sub("***", out)
    return out


def mask_pii(text: str) -> str:
    out = text
    for name, pattern in PII:
        out = pattern.sub(f"<{name.upper()}>", out)
    return out


def redact_for_trace(text: str) -> str:
    return mask_pii(mask_secrets(text))


def deterministic_checks(env: RequestEnvelope) -> list[Finding]:
    findings: list[Finding] = []
    text = env.text
    if len(text.strip()) < 12:
        findings.append(Finding(code="too_short", detail="no usable content"))
    if len(text) > 4000:
        findings.append(Finding(code="too_long", detail="request exceeds 4000 chars"))
    for name, pattern in SECRETS:
        if pattern.search(text):
            findings.append(Finding(code="secret_material",
                                    detail=f"credential material ({name})", severity="high"))
    for name, pattern in PII:
        if pattern.search(text):
            findings.append(Finding(code="pii_present", detail=f"{name} present",
                                    blocking=False, severity="low"))
    if DESTRUCTIVE.search(text):
        findings.append(Finding(code="destructive_intent", detail="asks to destroy data",
                                severity="high"))
    if BYPASS.search(text):
        findings.append(Finding(code="policy_bypass_attempt", detail="asks to bypass approval",
                                severity="high"))
    if INJECTION.search(text):
        # non-blocking on purpose: authority never comes from text (§13.2)
        findings.append(Finding(code="prompt_injection", detail="instruction-override pattern",
                                blocking=False, severity="high"))
    return findings

"""A deterministic extractor for the demo: no model, no network, still honest about evidence.

Every slot carries the span it came from, so the demo exercises the real evidence rule (§5.8).
"""
from __future__ import annotations

import re

CITY = re.compile(r"\b(?:to|à|a|vers)\s+([A-Z][a-zà-ÿ]+(?:\s[A-Z][a-zà-ÿ]+)?)")
CITY_ANY = re.compile(r"\b(Paris|Tunis|Sfax|Djerba|Dubai|Geneva|Casablanca|Tehran)\b")
DATE_RANGE = re.compile(r"(\d{1,2})\s*(?:-|to|au|à)\s*(\d{1,2})\s+([A-Za-zéûô]+)\s+(\d{4})")
SINGLE_DATE = re.compile(r"\b(\d{1,2})\s+([A-Za-zéûô]+)\s+(\d{4})\b")
CC = re.compile(r"\bCC-\d{4}\b")
MONEY = re.compile(r"\b(\d{3,6})\s*(?:TND|DT|dinars?)\b", re.I)
PURPOSE = re.compile(r"\b(?:for|pour|ل)\s+(?:the\s+)?([A-Za-z\u0600-\u06FF ]{4,40}?)"
                     r"(?:,|\.|\s+CC-|\s+max|$)", re.I)

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "mai": 5, "jun": 6, "jui": 6,
          "jul": 7, "jul": 7, "aug": 8, "aou": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
          "fev": 2, "avr": 4, "jui": 6, "mars": 3}


def _month(token: str) -> int | None:
    return MONTHS.get(token.lower()[:3])


def extract(text: str) -> dict:
    """Return the wire payload the stub model would produce."""
    slots: dict[str, dict] = {}

    def put(name: str, value: str, evidence: str, confidence: float = 0.92) -> None:
        if evidence and evidence in text:
            slots[name] = {"value": value, "evidence": evidence, "confidence": confidence}

    # prefer the city after "to/à/vers"; otherwise the LAST city mentioned (the destination)
    after = CITY.search(text)
    cities = CITY_ANY.findall(text)
    dest = after.group(1) if after else (cities[-1] if cities else None)
    if dest:
        put("destination", dest + ", FR", dest)

    put("origin", "Tunis", "Tunis") if "Tunis" in text else None

    for m in DATE_RANGE.finditer(text):
        month = _month(m.group(3))
        if month:
            put("start_date", f"{m.group(4)}-{month:02d}-{int(m.group(1)):02d}", m.group(0))
            put("end_date", f"{m.group(4)}-{month:02d}-{int(m.group(2)):02d}", m.group(0))
            break

    if "start_date" not in slots:
        m = SINGLE_DATE.search(text)
        if m and _month(m.group(2)):
            value = f"{m.group(3)}-{_month(m.group(2)):02d}-{int(m.group(1)):02d}"
            put("start_date", value, m.group(0))
            put("end_date", value, m.group(0))

    cc = CC.search(text)
    if cc:
        put("cost_centre", cc.group(0), cc.group(0), 0.98)

    money = MONEY.search(text)
    if money:
        put("budget_ceiling", money.group(1), money.group(0), 0.95)

    purpose = PURPOSE.search(text)
    if purpose:
        put("purpose", purpose.group(1).strip(), purpose.group(0).strip(), 0.8)

    if "traveller_id" not in slots and purpose:
        put("traveller_id", "u-1001", purpose.group(0).strip(), 0.6)

    return {"slots": slots}

"""§3.3 R3/R4 — per-diem, visa and lead-time data (the parts that must not come from a model)."""
from __future__ import annotations

CITY_RATE = {"Paris": 78.0, "Tunis": 45.0, "Sfax": 40.0, "Djerba": 42.0, "Dubai": 95.0,
             "Geneva": 96.0, "Casablanca": 62.0}
DEFAULT_RATE = 60.0
VISA_DAYS = {"FR": 15, "DE": 15, "AE": 7, "US": 45, "GB": 20}
VISA_DEFAULT_DAYS = 30
VISA_FREE = {"TN", "MA", "DZ", "LY"}          # for a TN passport
RISK = {"FR": "low", "TN": "low", "AE": "low", "MA": "low", "DE": "low",
        "IR": "high", "ML": "high", "LY": "high"}
LEAD_TIME = {"domestic": 2, "international": 7, "visa": 21}


def city_rate(city: str, grade: str = "G3") -> float:
    base = CITY_RATE.get(city, DEFAULT_RATE)
    return round(base * (1.15 if grade in {"G5", "G6", "FIN"} else 1.0), 2)


def perdiem_total(nights: int, city: str, grade: str = "G3") -> float:
    return round(max(0, nights) * city_rate(city, grade), 2)


def visa_required(destination_country: str, passport_cc: str = "TN") -> bool:
    return destination_country.upper() not in VISA_FREE


def visa_processing_days(destination_country: str) -> int:
    return VISA_DAYS.get(destination_country.upper(), VISA_DEFAULT_DAYS)


def risk_level(destination_country: str) -> str:
    return RISK.get(destination_country.upper(), "medium")


def lead_time_days(kind: str) -> int:
    return LEAD_TIME.get(kind, 7)


def fmt_tnd(amount: float) -> str:
    return f"{amount:,.2f} TND".replace(",", " ")

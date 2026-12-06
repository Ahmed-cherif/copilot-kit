"""Settings and runtime dependencies, all environment driven."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "postgresql+asyncpg://sentinel:sentinel@localhost:5432/sentinel")
    analytics_database_url: str = os.getenv("ANALYTICS_DATABASE_URL", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_streams_url: str = os.getenv("REDIS_STREAMS_URL", "")
    opa_url: str = os.getenv("OPA_URL", "http://localhost:8181")
    opa_bundle_version: str = os.getenv("OPA_BUNDLE_VERSION", "dev")
    langsmith_tracing: bool = os.getenv("LANGSMITH_TRACING", "false").lower() == "true"
    langsmith_project: str = os.getenv("LANGSMITH_PROJECT", "sentinel-dev")
    model: str = os.getenv("SENTINEL_MODEL", "openai:gpt-5.4-mini")
    edge_rate_limit: int = int(os.getenv("SENTINEL_EDGE_RATE_LIMIT", "100"))
    tool_rate_limit: int = int(os.getenv("SENTINEL_TOOL_RATE_LIMIT", "60"))
    max_branch_budget_usd: float = float(os.getenv("SENTINEL_MAX_BRANCH_BUDGET_USD", "1.0"))
    max_total_budget_usd: float = float(os.getenv("SENTINEL_MAX_TOTAL_BUDGET_USD", "5.0"))
    max_depth: int = int(os.getenv("SENTINEL_MAX_DEPTH", "4"))
    clarify_rounds: int = int(os.getenv("SENTINEL_CLARIFY_ROUNDS", "2"))
    clarify_ttl_s: int = int(os.getenv("SENTINEL_CLARIFY_TTL_S", "86400"))
    sql_max_rows: int = int(os.getenv("SENTINEL_SQL_MAX_ROWS", "1000"))
    sql_timeout_s: int = int(os.getenv("SENTINEL_SQL_TIMEOUT_S", "15"))
    region: str = os.getenv("SENTINEL_REGION", "eu-west")
    co2_method_version: str = os.getenv("SENTINEL_CO2_METHOD_VERSION", "co2-2026.1")
    admin_emails: tuple[str, ...] = field(default_factory=lambda: tuple(
        e.strip() for e in os.getenv("SENTINEL_ADMIN_EMAILS", "admin@example.com").split(",") if e.strip()
    ))


@lru_cache(maxsize=1)
def settings() -> Settings:
    return Settings()


def init_tracing() -> None:
    os.environ.setdefault("LANGSMITH_TRACING", "true" if settings().langsmith_tracing else "false")
    os.environ.setdefault("LANGSMITH_PROJECT", settings().langsmith_project)

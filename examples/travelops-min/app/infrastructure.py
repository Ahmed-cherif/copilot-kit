"""Test doubles used by the runnable subset (§14.1 of the book)."""
from __future__ import annotations

import asyncio


class StubModel:
    def __init__(self, payload):
        self.payload = payload

    def with_structured_output(self, schema):
        outer = self

        class _S:
            async def ainvoke(self, messages, **kwargs):
                return schema(**outer.payload)

            def invoke(self, messages, **kwargs):
                return schema(**outer.payload)

        return _S()

    async def ainvoke(self, messages, **kwargs):
        return None


class StubPolicy:
    def __init__(self, allow: bool = True, reason: str = "complete"):
        self.allow, self.reason, self.calls = allow, reason, []

    async def decide(self, payload):
        self.calls.append(payload)
        return {"allow": self.allow, "reason": self.reason}


class StubMCP:
    def __init__(self, fail=()):
        self.fail, self.calls = set(fail), []

    async def check(self, slots, ctx):
        self.calls.append(dict(slots))
        return sorted(self.fail)


def run(coro):
    return asyncio.run(coro)


dep = __import__(__name__, fromlist=["StubModel"])   # `from app.infrastructure import dep` works

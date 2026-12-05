import asyncio, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest


class StubModel:
    """Returns a queued ExtractionWire / QueryPlan, records what it saw."""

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
    def __init__(self, allow=True, reason="complete"):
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


@pytest.fixture
def env():
    from app.intake.contract import RequestEnvelope
    return RequestEnvelope(tenant_id="t1", requester_id="u1", client_request_id="c1",
                           text="from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND")


@pytest.fixture
def ctx():
    from app.intake.contract import GateContext
    return GateContext(tenant_id="t1", user_id="u1", role="requester")


def run(coro):
    return asyncio.run(coro)

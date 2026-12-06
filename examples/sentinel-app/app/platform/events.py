"""Event log: one sequence per execution, replayable after a disconnect."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

EVENT_TYPES = (
    "execution.queued",
    "execution.started",
    "node.started",
    "node.completed",
    "node.failed",
    "agent.delegated",
    "model.started",
    "tool.started",
    "tool.completed",
    "tool.denied",
    "approval.required",
    "approval.completed",
    "execution.completed",
    "execution.failed",
    "execution.cancelled",
)


class EventLog:
    """Rows first, pixels second. The UI renders the log; it never invents state."""

    def __init__(self, writer: Any | None = None, stream: Any | None = None) -> None:
        self.writer = writer
        self.stream = stream
        self._buffers: dict[str, list[dict[str, Any]]] = {}
        self._sequence: dict[str, int] = {}

    async def append(self, execution_id: str, event_type: str, node_id: str | None = None,
                     data: dict[str, Any] | None = None) -> dict[str, Any]:
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event type: {event_type}")
        sequence = self._sequence.get(execution_id, 0) + 1
        self._sequence[execution_id] = sequence
        event = {
            "execution_id": execution_id,
            "sequence": sequence,
            "event_type": event_type,
            "node_id": node_id,
            "data": data or {},
            "timestamp": datetime.utcnow().isoformat(),
        }
        self._buffers.setdefault(execution_id, []).append(event)
        if self.writer is not None:
            await self.writer.write(event)
        if self.stream is not None:
            await self.stream.publish(f"events:{execution_id}", json.dumps(event, default=str))
        return event

    async def since(self, execution_id: str, sequence: int = 0) -> list[dict[str, Any]]:
        """Replay every event after a sequence number. The client may trust only this order."""
        if self.writer is not None:
            rows = await self.writer.read_after(execution_id, sequence)
            if rows:
                return rows
        return [e for e in self._buffers.get(execution_id, []) if e["sequence"] > sequence]

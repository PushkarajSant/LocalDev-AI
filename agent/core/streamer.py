"""
SSE Streamer — Format and emit Server-Sent Events.

Provides utilities for constructing and streaming SSE events
from the agent to the frontend. Each event is a JSON dict
with a 'type' key and payload data.
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator

from models.message import EventType, StreamEvent

logger = logging.getLogger(__name__)


def format_sse_event(event_type: EventType, **data: Any) -> str:
    """Format a single SSE event as a data line.

    Args:
        event_type: The event category.
        **data: Payload key-value pairs.

    Returns:
        Formatted SSE string: 'data: {"type": "...", ...}\\n\\n'
    """
    payload = {"type": event_type.value, **data}
    return f"data: {json.dumps(payload)}\n\n"


def status_event(message: str) -> str:
    """Emit a status update event."""
    return format_sse_event(EventType.STATUS, message=message)


def plan_event(steps: list[dict]) -> str:
    """Emit the full plan before execution begins."""
    return format_sse_event(EventType.PLAN, steps=steps)


def step_start_event(index: int, tool: str, args: dict) -> str:
    """Emit when a tool call step begins."""
    return format_sse_event(EventType.STEP_START, index=index, tool=tool, args=args)


def step_result_event(index: int, output: str, success: bool, duration_ms: int = 0) -> str:
    """Emit the result of a completed tool call step."""
    return format_sse_event(
        EventType.STEP_RESULT,
        index=index,
        output=output,
        success=success,
        duration_ms=duration_ms,
    )


def thinking_event(content: str) -> str:
    """Emit LLM chain-of-thought content (from Qwen3 /think mode)."""
    return format_sse_event(EventType.THINKING, content=content)


def complete_event(summary: str, steps_completed: int, duration_ms: int) -> str:
    """Emit task completion event with summary."""
    return format_sse_event(
        EventType.COMPLETE,
        summary=summary,
        steps_completed=steps_completed,
        duration_ms=duration_ms,
    )


def error_event(message: str, recoverable: bool = False) -> str:
    """Emit an error event."""
    return format_sse_event(EventType.ERROR, message=message, recoverable=recoverable)


class EventStream:
    """Collects SSE events for async streaming.

    Usage:
        stream = EventStream()
        stream.emit_status("Processing...")
        async for chunk in stream.generate():
            yield chunk
    """

    def __init__(self) -> None:
        self._events: list[str] = []

    def emit(self, event: str) -> None:
        """Add a pre-formatted SSE event to the stream."""
        self._events.append(event)

    def emit_status(self, message: str) -> None:
        """Convenience: add a status event."""
        self._events.append(status_event(message))

    def emit_error(self, message: str, recoverable: bool = False) -> None:
        """Convenience: add an error event."""
        self._events.append(error_event(message, recoverable))

    async def generate(self) -> AsyncGenerator[str, None]:
        """Yield all collected events as an async generator.

        This is used as the body of a StreamingResponse.
        """
        for event in self._events:
            yield event

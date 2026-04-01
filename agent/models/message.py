"""
Pydantic models for messaging and streaming.

Defines data structures for SSE streaming, health checks, and API responses:
- StreamEvent: a single server-sent event with type and data
- HealthResponse: agent health check response
- ToolInfo: tool metadata for the /api/tools endpoint
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Types of events streamed to the frontend via SSE."""
    STATUS = "status"
    PLAN = "plan"
    STEP_START = "step_start"
    STEP_RESULT = "step_result"
    THINKING = "thinking"
    COMPLETE = "complete"
    ERROR = "error"


class StreamEvent(BaseModel):
    """A single SSE event sent to the frontend.

    Attributes:
        type: The event category (status, plan, step_start, etc.).
        data: Arbitrary payload data for this event.
    """
    type: EventType
    data: dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        """Format this event as an SSE data line."""
        import json
        payload = {"type": self.type.value, **self.data}
        return f"data: {json.dumps(payload)}\n\n"


class AgentStatus(str, Enum):
    """Overall agent readiness status."""
    READY = "ready"
    INITIALIZING = "initializing"
    LLM_UNAVAILABLE = "llm_unavailable"


class HealthResponse(BaseModel):
    """Response payload for GET /api/health.

    Attributes:
        status: Current agent status.
        llm_connected: Whether the LLM service is reachable.
        llm_model: Name of the loaded LLM model.
        tools_registered: Number of tools available in the registry.
        workspace: Absolute path to the workspace directory.
    """
    status: AgentStatus
    llm_connected: bool = False
    llm_model: str = ""
    tools_registered: int = 0
    workspace: str = ""


class ToolInfo(BaseModel):
    """Metadata about an available tool, returned by GET /api/tools.

    Attributes:
        name: Tool identifier used in plans.
        description: Human-readable description of the tool.
        schema_: JSON Schema for the tool's arguments.
    """
    name: str
    description: str
    schema_: dict[str, Any] = Field(default_factory=dict, alias="schema")

    model_config = {"populate_by_name": True}

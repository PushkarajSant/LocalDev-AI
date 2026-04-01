"""
Pydantic models for task planning and execution.

Defines the core data structures used throughout the agent:
- ToolCall: a single planned tool invocation
- StepResult: outcome of executing one tool call
- ExecutionResult: aggregate result of a full plan execution
- TaskRequest: incoming user task submission
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Status of a task through its lifecycle."""
    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ToolCall(BaseModel):
    """A single tool invocation in a plan.

    Attributes:
        tool: Name of the tool to invoke (must exist in the registry).
        args: Keyword arguments to pass to the tool's execute method.
        confirm: If True, this is a destructive operation requiring user confirmation.
        description: Optional human-readable description of what this step does.
    """
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    confirm: bool = False
    description: str | None = None


class StepResult(BaseModel):
    """Result of executing a single tool call.

    Attributes:
        index: Zero-based index of this step in the plan.
        tool: Name of the tool that was executed.
        args: Arguments that were passed to the tool.
        success: Whether the tool execution succeeded.
        output: Combined stdout/stderr or tool output.
        error: Error message if the step failed.
        duration_ms: Time taken to execute this step in milliseconds.
        retried: Whether this step was retried after an initial failure.
    """
    index: int
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    success: bool
    output: str = ""
    error: str | None = None
    duration_ms: int = 0
    retried: bool = False


class ExecutionResult(BaseModel):
    """Aggregate result of executing a full plan.

    Attributes:
        steps: List of individual step results.
        steps_completed: Number of steps that completed successfully.
        steps_failed: Number of steps that failed.
        total_duration_ms: Total wall-clock time for the entire execution.
        success: True if all steps completed without error.
        error: Top-level error message if execution was aborted.
    """
    steps: list[StepResult] = Field(default_factory=list)
    steps_completed: int = 0
    steps_failed: int = 0
    total_duration_ms: int = 0
    success: bool = True
    error: str | None = None


class TaskRequest(BaseModel):
    """Incoming task submission from the user.

    Attributes:
        task: Natural language description of what the user wants to do.
        session_id: Optional session identifier for grouping related tasks.
    """
    task: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None

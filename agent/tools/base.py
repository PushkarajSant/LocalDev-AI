"""
Base classes for the tool system.

All tools inherit from BaseTool and return ToolResult instances.
This provides a consistent interface for the executor to invoke tools
and handle their results uniformly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel


class ToolResult(BaseModel):
    """Standardized result returned by every tool execution.

    Attributes:
        success: Whether the operation completed without error.
        output: Human-readable output or data from the operation.
        error: Error message if the operation failed.
        retryable: Whether a retry might resolve the failure.
    """
    success: bool
    output: str
    error: str | None = None
    retryable: bool = False


class SecurityError(Exception):
    """Raised when a tool operation violates a security constraint.

    Examples: path traversal, blocked commands, unauthorized package managers.
    """
    pass


class BaseTool(ABC):
    """Abstract base class for all tools.

    Subclasses must define name, description, and implement
    get_schema() and execute(). The registry and executor use
    these to discover, validate, and invoke tools.

    Attributes:
        name: Unique identifier for this tool (used in plans).
        description: Human-readable description (injected into LLM prompt).
        retryable: Whether the executor should retry on failure.
    """
    name: str = ""
    description: str = ""
    retryable: bool = False

    @abstractmethod
    def get_schema(self) -> dict:
        """Return JSON Schema describing this tool's accepted arguments.

        Returns:
            A dict conforming to JSON Schema draft-07, with 'type', 'properties',
            and 'required' keys at minimum.
        """
        ...

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """Execute the tool with the given arguments.

        Args:
            **kwargs: Arguments matching this tool's schema.

        Returns:
            ToolResult with success status, output, and optional error.

        Raises:
            SecurityError: If the operation violates a security constraint.
        """
        ...

    def __repr__(self) -> str:
        return f"<Tool: {self.name}>"

"""
Tests for the agent orchestration layer.

Tests the planner's response parsing, tool call validation,
and executor's control flow.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.planner import (
    PlanningError,
    _clean_json_response,
    _extract_thinking_content,
    _parse_plan,
    _should_use_thinking,
    _validate_tool_calls,
)
from core.executor import execute_plan
from models.task import ToolCall
from tools.registry import ToolRegistry
from tools.base import BaseTool, ToolResult


# ─────────────────────────────────────────────
# Planner Tests
# ─────────────────────────────────────────────

class TestPlannerHelpers:
    """Test planner utility functions."""

    def test_should_use_thinking_simple_task(self):
        """Short simple tasks should use no_think mode."""
        assert _should_use_thinking("List files") is False
        assert _should_use_thinking("Show system info") is False

    def test_should_use_thinking_complex_task(self):
        """Complex or long tasks should use think mode."""
        assert _should_use_thinking("Setup a full Docker environment with nginx and postgres") is True
        assert _should_use_thinking("scaffold a terraform project") is True
        assert _should_use_thinking("configure the development environment for python") is True

    def test_should_use_thinking_long_task(self):
        """Tasks with many words should use think mode."""
        long_task = " ".join(["word"] * 20)
        assert _should_use_thinking(long_task) is True

    def test_extract_thinking_content(self):
        """Test extraction of <think> tags."""
        response = "<think>I need to analyze this</think>{\"plan\": []}"
        thinking, cleaned = _extract_thinking_content(response)
        assert thinking == "I need to analyze this"
        assert cleaned == '{"plan": []}'

    def test_extract_thinking_no_tags(self):
        """Test response without think tags."""
        response = '{"plan": []}'
        thinking, cleaned = _extract_thinking_content(response)
        assert thinking is None
        assert cleaned == response

    def test_clean_json_response_fences(self):
        """Test stripping markdown fences."""
        raw = '```json\n{"plan": []}\n```'
        assert _clean_json_response(raw) == '{"plan": []}'

    def test_clean_json_response_plain(self):
        """Test that plain JSON is unchanged."""
        raw = '{"plan": []}'
        assert _clean_json_response(raw) == raw

    def test_parse_plan_with_wrapper(self):
        """Test parsing {"plan": [...]} format."""
        raw = '{"plan": [{"tool": "echo", "args": {}}]}'
        result = _parse_plan(raw)
        assert len(result) == 1
        assert result[0]["tool"] == "echo"

    def test_parse_plan_bare_array(self):
        """Test parsing bare [...] format."""
        raw = '[{"tool": "echo", "args": {}}]'
        result = _parse_plan(raw)
        assert len(result) == 1

    def test_parse_plan_invalid_json(self):
        """Test that invalid JSON raises PlanningError."""
        with pytest.raises(PlanningError, match="Invalid JSON"):
            _parse_plan("not json at all")

    def test_parse_plan_unexpected_format(self):
        """Test that unexpected JSON types raise PlanningError."""
        with pytest.raises(PlanningError, match="Unexpected response"):
            _parse_plan('"just a string"')

    def test_validate_tool_calls_valid(self):
        """Test validation of valid tool calls."""
        registry = ToolRegistry()
        mock_tool = MagicMock()
        mock_tool.name = "run_command"
        registry.register(mock_tool)

        raw = [{"tool": "run_command", "args": {"command": "echo hi"}}]
        result = _validate_tool_calls(raw, registry)
        assert len(result) == 1
        assert result[0].tool == "run_command"

    def test_validate_tool_calls_unknown_tool(self):
        """Test that unknown tools raise PlanningError."""
        registry = ToolRegistry()
        raw = [{"tool": "nonexistent_tool", "args": {}}]
        with pytest.raises(PlanningError, match="unknown tool"):
            _validate_tool_calls(raw, registry)

    def test_validate_pseudo_tools(self):
        """Test that pseudo-tools (summarize, ask_user) are accepted."""
        registry = ToolRegistry()
        raw = [
            {"tool": "summarize", "args": {"template": "Done"}},
            {"tool": "ask_user", "args": {"message": "Confirm?"}},
        ]
        result = _validate_tool_calls(raw, registry)
        assert len(result) == 2


# ─────────────────────────────────────────────
# Executor Tests
# ─────────────────────────────────────────────

class TestExecutor:
    """Test the plan execution engine."""

    def _make_mock_tool(self, name: str, success: bool = True, retryable: bool = False) -> BaseTool:
        """Create a mock tool with configurable behavior."""
        tool = MagicMock(spec=BaseTool)
        tool.name = name
        tool.retryable = retryable
        tool.execute = AsyncMock(
            return_value=ToolResult(
                success=success,
                output=f"Output from {name}",
                error=None if success else f"{name} failed",
            )
        )
        return tool

    @pytest.mark.asyncio
    async def test_successful_execution(self):
        """Test executing a plan where all steps succeed."""
        registry = ToolRegistry()
        tool = self._make_mock_tool("test_tool")
        registry._tools["test_tool"] = tool

        plan = [ToolCall(tool="test_tool", args={"key": "value"})]
        result = await execute_plan(plan, registry)

        assert result.success is True
        assert result.steps_completed == 1
        assert result.steps_failed == 0
        assert len(result.steps) == 1

    @pytest.mark.asyncio
    async def test_failed_step_stops_execution(self):
        """Test that a failed non-retryable step stops execution."""
        registry = ToolRegistry()
        fail_tool = self._make_mock_tool("fail_tool", success=False)
        ok_tool = self._make_mock_tool("ok_tool")
        registry._tools["fail_tool"] = fail_tool
        registry._tools["ok_tool"] = ok_tool

        plan = [
            ToolCall(tool="fail_tool", args={}),
            ToolCall(tool="ok_tool", args={}),  # Should not execute
        ]
        result = await execute_plan(plan, registry)

        assert result.success is False
        assert result.steps_completed == 0
        assert result.steps_failed == 1
        assert len(result.steps) == 1  # Only the failed step

    @pytest.mark.asyncio
    async def test_pseudo_tools_skip(self):
        """Test that pseudo-tools (summarize) are handled without registry."""
        registry = ToolRegistry()
        plan = [ToolCall(tool="summarize", args={"template": "Done"})]
        result = await execute_plan(plan, registry)

        assert result.success is True
        assert result.steps_completed == 1

    @pytest.mark.asyncio
    async def test_unknown_tool_stops_execution(self):
        """Test that an unknown tool in the plan stops execution."""
        registry = ToolRegistry()
        plan = [ToolCall(tool="nonexistent", args={})]
        result = await execute_plan(plan, registry)

        assert result.success is False
        assert result.steps_failed == 1

    @pytest.mark.asyncio
    async def test_callbacks_called(self):
        """Test that step callbacks are invoked."""
        registry = ToolRegistry()
        tool = self._make_mock_tool("test_tool")
        registry._tools["test_tool"] = tool

        on_start = AsyncMock()
        on_complete = AsyncMock()

        plan = [ToolCall(tool="test_tool", args={})]
        await execute_plan(
            plan, registry,
            on_step_start=on_start,
            on_step_complete=on_complete,
        )

        on_start.assert_called_once()
        on_complete.assert_called_once()

"""
Executor — Sequential plan execution engine.

Runs tool calls one at a time, emitting callbacks at each step for
real-time streaming to the frontend. Handles retries for retryable
tools and stops execution on non-retryable failures.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Awaitable

from models.task import ExecutionResult, StepResult, ToolCall
from tools.base import SecurityError, ToolResult
from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# Type alias for step callbacks
StepCallback = Callable[..., Awaitable[None]]


async def execute_plan(
    plan: list[ToolCall],
    registry: ToolRegistry,
    on_step_start: StepCallback | None = None,
    on_step_complete: StepCallback | None = None,
    on_step_error: StepCallback | None = None,
) -> ExecutionResult:
    """Execute a list of tool calls sequentially.

    Tool calls are executed in order. If a step fails:
    - If the tool is retryable, retry once after a 2-second delay.
    - If the tool is not retryable (or retry also fails), stop execution
      immediately and return partial results.

    Args:
        plan: Ordered list of ToolCall instances to execute.
        registry: Tool registry to look up tool instances.
        on_step_start: Async callback(index, tool_name, args) before each step.
        on_step_complete: Async callback(index, result) after successful step.
        on_step_error: Async callback(index, error) after failed step.

    Returns:
        ExecutionResult with per-step outcomes and aggregate stats.
    """
    result = ExecutionResult()
    start_time = time.monotonic()

    for i, call in enumerate(plan):
        # Skip pseudo-tools (summarize, ask_user) — handled by the agent
        if call.tool in ("summarize", "ask_user"):
            step = StepResult(
                index=i,
                tool=call.tool,
                args=call.args,
                success=True,
                output=call.args.get("template", call.args.get("message", "")),
            )
            result.steps.append(step)
            result.steps_completed += 1
            if on_step_complete:
                await on_step_complete(i, step)
            continue

        # Look up the tool
        tool = registry.get(call.tool)
        if tool is None:
            error_msg = f"Tool '{call.tool}' not found in registry"
            logger.error(error_msg)
            step = StepResult(
                index=i, tool=call.tool, args=call.args,
                success=False, error=error_msg,
            )
            result.steps.append(step)
            result.steps_failed += 1
            result.success = False
            result.error = error_msg
            if on_step_error:
                await on_step_error(i, error_msg)
            break

        # Notify: step starting
        if on_step_start:
            await on_step_start(i, call.tool, call.args)

        # Execute the tool
        step_result = await _execute_single_step(
            index=i,
            tool=tool,
            args=call.args,
        )

        # Handle failure with retry
        if not step_result.success and tool.retryable:
            logger.warning(
                "Step %d (%s) failed, retrying in 2s...", i, call.tool
            )
            await asyncio.sleep(2)
            step_result = await _execute_single_step(
                index=i,
                tool=tool,
                args=call.args,
            )
            step_result.retried = True

        result.steps.append(step_result)

        if step_result.success:
            result.steps_completed += 1
            if on_step_complete:
                await on_step_complete(i, step_result)
        else:
            result.steps_failed += 1
            result.success = False
            result.error = step_result.error
            if on_step_error:
                await on_step_error(i, step_result.error or "Unknown error")
            # Stop execution on non-retryable failure or retry failure
            logger.error(
                "Step %d (%s) failed permanently, stopping execution",
                i, call.tool,
            )
            break

    result.total_duration_ms = int((time.monotonic() - start_time) * 1000)
    logger.info(
        "Execution complete: %d/%d steps succeeded in %dms",
        result.steps_completed,
        len(plan),
        result.total_duration_ms,
    )
    return result


async def _execute_single_step(
    index: int,
    tool: Any,
    args: dict[str, Any],
) -> StepResult:
    """Execute a single tool call and return a StepResult.

    Args:
        index: Step index in the plan.
        tool: The tool instance to execute.
        args: Arguments to pass to the tool.

    Returns:
        StepResult with execution outcome.
    """
    step_start = time.monotonic()

    try:
        logger.debug("Executing step %d: %s(%s)", index, tool.name, args)
        tool_result: ToolResult = await tool.execute(**args)
        duration_ms = int((time.monotonic() - step_start) * 1000)

        return StepResult(
            index=index,
            tool=tool.name,
            args=args,
            success=tool_result.success,
            output=tool_result.output,
            error=tool_result.error,
            duration_ms=duration_ms,
        )

    except SecurityError as exc:
        duration_ms = int((time.monotonic() - step_start) * 1000)
        logger.warning("Security error in step %d: %s", index, exc)
        return StepResult(
            index=index,
            tool=tool.name,
            args=args,
            success=False,
            output="",
            error=f"Security violation: {exc}",
            duration_ms=duration_ms,
        )

    except Exception as exc:
        duration_ms = int((time.monotonic() - step_start) * 1000)
        logger.error(
            "Unexpected error in step %d (%s): %s",
            index, tool.name, exc, exc_info=True,
        )
        return StepResult(
            index=index,
            tool=tool.name,
            args=args,
            success=False,
            output="",
            error=f"Unexpected error: {exc}",
            duration_ms=duration_ms,
        )

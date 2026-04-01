"""
ReAct Agent — Iterative Reasoning and Acting Engine.

This module replaces the static planner. It loops:
1. Send conversation history (Task + previous tool results) to the LLM.
2. LLM responds with a Thought and exactly one Action (tool call).
3. The agent executes the tool natively.
4. The tool's output is appended as an Observation.
5. Repeats until the LLM outputs a final "summarize" or "task_complete" tool.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import AsyncGenerator, TYPE_CHECKING

import httpx

from config import settings
from models.task import StepResult, ToolCall
from tools.base import ToolResult

if TYPE_CHECKING:
    from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Strict ReAct Prompt for Small Models (0.6B)
# ─────────────────────────────────────────────
REACT_SYSTEM_PROMPT = """You are LocalDev AI, a precise local developer assistant.

You have access to the following tools:
{tool_schemas}

HOST FILESYSTEM:
- The user's files are at: /workspace

INSTRUCTIONS:
You must solve the user's task by using tools iteratively.
Always respond in the following rigid format:

Thought: Write a short, single sentence explaining what you need to do next.
Action: {{"tool": "tool_name", "args": {{"key": "value"}}}}

RULES:
1. ONLY output one Thought and one Action per turn.
2. The Action MUST be valid JSON.
3. If you do not know the answer, use a tool like 'search_web' or 'run_command' to find out.
4. When you have finished the user's task entirely, you MUST output the Action: {{"tool": "task_complete", "args": {{"summary": "Brief summary of what was done"}}}}
"""

class ReActError(Exception):
    pass

async def execute_react_loop(
    task: str,
    registry: ToolRegistry,
    system_context: dict | None = None,
) -> AsyncGenerator[str, None]:
    """
    Execute the task using a ReAct loop. Yields SSE event strings for the UI.
    Note: Returns an AsyncGenerator of strings, not a parsed object.
    """
    from core.streamer import status_event, thinking_event, step_start_event, step_result_event, error_event

    tool_schemas = registry.get_schema_as_prompt_string()
    # Add our built-in terminating tool to the schema
    tool_schemas += "\n- name: task_complete\n  description: Call this tool when the original user task is completely finished.\n  parameters:\n    summary: string (A brief summary of what was accomplished)"
    
    system_prompt = REACT_SYSTEM_PROMPT.format(tool_schemas=tool_schemas)

    messages = [
        {"role": "system", "content": system_prompt},
    ]
    
    if system_context:
        context_str = json.dumps(system_context, indent=2)
        messages.append({"role": "user", "content": f"System context:\n{context_str}\n\nTask: {task}"})
    else:
        messages.append({"role": "user", "content": f"Task: {task}"})

    max_iterations = 10
    step_count = 0
    total_start_time = time.monotonic()

    yield status_event("Starting ReAct loop...")
    
    timeout = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        for iteration in range(max_iterations):
            yield status_event(f"Thinking (step {iteration + 1})...")
            
            # 1. Call LLM
            try:
                response = await client.post(
                    f"{settings.llm_base_url}/v1/chat/completions",
                    json={
                        "model": settings.llm_model,
                        "messages": messages,
                        "temperature": 0.1,
                        "stop": ["Observation:"], # Stop before hallucinating observations
                    },
                )
                response.raise_for_status()
                data = response.json()
                reply_text = data["choices"][0]["message"]["content"].strip()
            except Exception as e:
                logger.error(f"LLM request failed: {e}")
                yield error_event(f"LLM communication error: {str(e)}", recoverable=False)
                return

            messages.append({"role": "assistant", "content": reply_text})

            # 2. Parse Thought and Action
            thought_match = re.search(r"Thought:\s*(.*?)\nAction:", reply_text, re.DOTALL | re.IGNORECASE)
            action_match = re.search(r"Action:\s*(\{.*?\})", reply_text, re.DOTALL | re.IGNORECASE)

            if not action_match:
                # Malformed output. Append error as observation to force correction.
                obs = "Error: Invalid format. You must provide exactly 'Thought: ... \nAction: {...}'"
                messages.append({"role": "user", "content": f"Observation: {obs}"})
                yield thinking_event(reply_text + "\n\n[Warning: Malformed output, retrying]")
                continue

            thought = thought_match.group(1).strip() if thought_match else "Proceeding with action."
            action_json_str = action_match.group(1).strip()

            yield thinking_event(thought)

            try:
                action = json.loads(action_json_str)
            except json.JSONDecodeError:
                obs = "Error: Action is not valid JSON."
                messages.append({"role": "user", "content": f"Observation: {obs}"})
                yield error_event(obs, recoverable=True)
                continue

            tool_name = action.get("tool")
            args = action.get("args", {})

            # 3. Check for completion or execute
            if tool_name == "task_complete" or tool_name == "summarize":
                summary = args.get("summary", args.get("template", "Task complete."))
                duration_ms = int((time.monotonic() - total_start_time) * 1000)
                from core.streamer import complete_event
                yield complete_event(summary, step_count, duration_ms)
                return

            # Yield UI event for step start
            yield step_start_event(step_count, tool_name, args)
            
            tool = registry.get(tool_name)
            if not tool:
                obs = f"Error: Tool '{tool_name}' not found."
                messages.append({"role": "user", "content": f"Observation: {obs}"})
                yield step_result_event(step_count, obs, False)
                continue

            # 4. Execute tool
            start_t = time.monotonic()
            try:
                # Some tools are synchronous, some might be async. 
                # Our tools.base.Tool generally has `async def execute` or `def execute`.
                # localdev-ai's Tool objects use `async def execute`
                tool_result = await tool.execute(**args)
                obs_text = tool_result.output
                success = tool_result.success
            except Exception as e:
                obs_text = f"Tool execution crashed: {str(e)}"
                success = False

            duration = int((time.monotonic() - start_t) * 1000)
            
            # 5. Yield UI event for step result
            yield step_result_event(step_count, obs_text, success, duration)
            
            # Append observation
            messages.append({"role": "user", "content": f"Observation: {obs_text}"})
            step_count += 1

        # End of loop
        yield error_event("ReAct loop reached maximum iterations (10) without completing the task.", recoverable=False)

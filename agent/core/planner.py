"""
Planner — LLM integration for generating tool call plans.

This module:
1. Builds the system prompt with tool schemas
2. Calls the local Qwen3-1.7B via llama.cpp's OpenAI-compatible API
3. Toggles /think vs /no_think based on task complexity
4. Parses JSON plans with retry logic on parse failures
5. Validates tool calls against the registry
"""

from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING

import httpx

from config import settings
from models.task import ToolCall

if TYPE_CHECKING:
    from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# System Prompt Template (tuned for Qwen3)
# ─────────────────────────────────────────────
SYSTEM_PROMPT_TEMPLATE = """You are LocalDev AI, an expert developer assistant that executes tasks on a user's local machine.

You have access to the following tools:
{tool_schemas}

HOST FILESYSTEM:
- The user's host files are mapped directly entirely within: /workspace
- When the user mentions "my files", "my downloads", "my documents", "my desktop", etc., use paths under /workspace
- Examples: /workspace/Downloads, /workspace/Documents, /workspace/Desktop
- The project workspace is at: /workspace
- For run_command, use working_dir to set the correct directory

RULES:
1. Always respond with a JSON object containing a "plan" array of tool calls
2. Each tool call has: {{"tool": "tool_name", "args": {{key: value}}}}
3. Plan ALL steps upfront before any execution begins
4. Maximum {max_steps} steps per plan
5. For destructive operations (delete, overwrite), add {{"confirm": true}} to the tool call
6. If a task is ambiguous, add a clarification step using the tool: "ask_user"
7. After planning, add a final step: {{"tool": "summarize", "args": {{"template": "brief summary of what was done"}}}}

RESPOND ONLY WITH VALID JSON. NO PROSE. NO MARKDOWN FENCES."""

# Keywords that indicate a complex task (use /think mode)
COMPLEX_KEYWORDS = frozenset({
    "setup", "environment", "configure", "scaffold", "install",
    "create project", "docker", "terraform", "kubernetes",
    "deploy", "migrate", "refactor", "debug", "troubleshoot",
})


class PlanningError(Exception):
    """Raised when plan generation or parsing fails."""
    pass


def _should_use_thinking(task: str) -> bool:
    """Determine whether to use Qwen3's /think mode for this task.

    Heuristic: use thinking mode if:
    - Task word count > 15, OR
    - Task contains any complex keywords

    Args:
        task: The user's natural language task.

    Returns:
        True if thinking mode should be enabled.
    """
    word_count = len(task.split())
    task_lower = task.lower()

    if word_count > 15:
        return True

    for keyword in COMPLEX_KEYWORDS:
        if keyword in task_lower:
            return True

    return False


def _extract_thinking_content(response_text: str) -> tuple[str | None, str]:
    """Extract chain-of-thought content from Qwen3 <think> tags.

    Args:
        response_text: Raw LLM response text.

    Returns:
        Tuple of (thinking_content or None, cleaned_response).
    """
    think_match = re.search(r"<think>(.*?)</think>", response_text, re.DOTALL)
    if think_match:
        thinking = think_match.group(1).strip()
        cleaned = re.sub(r"<think>.*?</think>", "", response_text, flags=re.DOTALL).strip()
        return thinking, cleaned
    return None, response_text


def _clean_json_response(text: str) -> str:
    """Extract and clean the JSON portion from the LLM response.

    Args:
        text: Raw LLM response text (after think tag removal).

    Returns:
        Cleaned string that should be parseable as JSON.
    """
    # Try to find the JSON block within the text
    # Look for the first { or [ and the last } or ]
    text = text.strip()
    match = re.search(r'(\{.*\}|\[.*\])', text, re.DOTALL)
    if match:
        return match.group(1).strip()
    
    return text


def _parse_plan(raw_json: str) -> list[dict]:
    """Parse a JSON plan from the LLM response.

    Handles both {"plan": [...]} wrapper and bare [...] array formats.

    Args:
        raw_json: Cleaned JSON string.

    Returns:
        List of tool call dicts.

    Raises:
        PlanningError: If parsing fails.
    """
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise PlanningError(f"Invalid JSON from LLM: {exc}\nRaw: {raw_json[:500]}")

    # Handle {"plan": [...]} format
    if isinstance(parsed, dict) and "plan" in parsed:
        plan = parsed["plan"]
        if isinstance(plan, list):
            return plan
        raise PlanningError(f"'plan' key exists but is not a list: {type(plan)}")

    # Handle bare [...] format
    if isinstance(parsed, list):
        return parsed

    raise PlanningError(
        f"Unexpected response format: expected list or dict with 'plan' key, "
        f"got {type(parsed)}"
    )


def _validate_tool_calls(
    raw_calls: list[dict], registry: ToolRegistry
) -> list[ToolCall]:
    """Validate and convert raw dicts to ToolCall models.

    Args:
        raw_calls: List of tool call dicts from the LLM.
        registry: The tool registry for name validation.

    Returns:
        List of validated ToolCall instances.

    Raises:
        PlanningError: If a tool name is not in the registry.
    """
    validated: list[ToolCall] = []
    known_tools = set(registry.get_tool_names())
    # Built-in pseudo-tools that don't need registry entries
    pseudo_tools = {"summarize", "ask_user"}

    for i, call in enumerate(raw_calls):
        tool_name = call.get("tool", "")
        if not tool_name:
            raise PlanningError(f"Step {i}: missing 'tool' key in {call}")

        if tool_name not in known_tools and tool_name not in pseudo_tools:
            raise PlanningError(
                f"Step {i}: unknown tool '{tool_name}'. "
                f"Available: {sorted(known_tools | pseudo_tools)}"
            )

        validated.append(ToolCall(
            tool=tool_name,
            args=call.get("args", {}),
            confirm=call.get("confirm", False),
            description=call.get("description"),
        ))

    return validated


async def generate_plan(
    task: str,
    registry: ToolRegistry,
    context: dict | None = None,
) -> tuple[list[ToolCall], str | None]:
    """Generate an execution plan by calling the local LLM.

    Args:
        task: The user's natural language task description.
        registry: Tool registry for schema injection and validation.
        context: Optional additional context (e.g., system info).

    Returns:
        Tuple of (list of validated ToolCall instances, optional thinking content).

    Raises:
        PlanningError: If planning fails after all retries.
    """
    # Build the system prompt
    tool_schemas = registry.get_schema_as_prompt_string()
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        tool_schemas=tool_schemas,
        max_steps=settings.max_tool_steps,
    )

    # Decide on thinking mode — use XML tags to avoid LLM confusing
    # the toggle with file paths (e.g. "/no_think" parsed as a path)
    use_thinking = _should_use_thinking(task)
    if use_thinking:
        thinking_tag = "<think_mode>enabled</think_mode>"
    else:
        thinking_tag = "<think_mode>disabled</think_mode>"
    user_message = f"{thinking_tag}\n\nTask: {task}"

    # Add context if available
    if context:
        context_str = json.dumps(context, indent=2)
        user_message = f"System context:\n{context_str}\n\nTask: {user_message}"

    logger.info(
        "Generating plan for task (thinking=%s): %s",
        use_thinking, task[:100],
    )

    # Retry loop — up to 3 attempts
    last_error = ""
    thinking_content = None

    for attempt in range(3):
        prompt = user_message
        if attempt > 0 and last_error:
            prompt += (
                f"\n\n[RETRY {attempt}/3] Your previous response was invalid: "
                f"{last_error}\nPlease respond with ONLY valid JSON."
            )

        try:
            # Use explicit timeout config — CPU inference is slow.
            # connect: time to establish TCP connection (fast, same network)
            # read: time waiting for chunks of the response (needs to be high for CPU inference)
            # write: time to send the request
            # pool: time waiting for a connection from the pool
            timeout = httpx.Timeout(
                connect=10.0,
                read=300.0,  # 5 minutes — CPU inference is very slow
                write=30.0,
                pool=10.0,
            )
            async with httpx.AsyncClient(timeout=timeout) as client:
                logger.info("Sending request to LLM (attempt %d)...", attempt + 1)
                response = await client.post(
                    f"{settings.llm_base_url}/v1/chat/completions",
                    json={
                        "model": settings.llm_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                        "stream": False,
                        "temperature": 0.1,
                        "top_p": 0.95,
                    },
                )
                response.raise_for_status()
                logger.info("LLM response received (attempt %d)", attempt + 1)

        except httpx.HTTPStatusError as exc:
            last_error = f"LLM returned HTTP {exc.response.status_code}"
            logger.error("LLM HTTP error on attempt %d: %s", attempt + 1, last_error)
            continue
        except httpx.ReadTimeout:
            last_error = "LLM read timeout — model took too long to respond (>300s)"
            logger.error("LLM read timeout on attempt %d", attempt + 1)
            continue
        except httpx.RequestError as exc:
            last_error = f"LLM connection error: {type(exc).__name__}: {exc}"
            logger.error("LLM connection error on attempt %d: %s", attempt + 1, last_error)
            continue

        # Extract the response content
        try:
            data = response.json()
            raw_text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            last_error = f"Failed to extract LLM response: {exc}"
            logger.error("Response extraction error: %s", last_error)
            continue

        # Extract thinking content (if present)
        thinking, cleaned = _extract_thinking_content(raw_text)
        if thinking:
            thinking_content = thinking

        # Clean and parse JSON
        cleaned = _clean_json_response(cleaned)

        try:
            raw_calls = _parse_plan(cleaned)
            validated = _validate_tool_calls(raw_calls, registry)
            logger.info(
                "Plan generated successfully: %d steps (attempt %d)",
                len(validated), attempt + 1,
            )
            return validated, thinking_content
        except PlanningError as exc:
            last_error = str(exc)
            logger.warning(
                "Plan parsing failed on attempt %d: %s", attempt + 1, last_error
            )
            continue

    # All retries exhausted
    raise PlanningError(
        f"Failed to generate a valid plan after 3 attempts. Last error: {last_error}"
    )

"""
Agent — Main orchestrator that ties playbooks, planning, execution, and streaming together.

Flow:
1. Emit "Analyzing task..." status
2. Try playbook match (instant keyword matching)
3. If no playbook match, fall back to LLM planner
4. Emit the full plan to the user (for preview before execution)
5. Execute each step, streaming start/result events in real time
6. Emit completion summary or error
"""

from __future__ import annotations

import logging
import re
import uuid
import yaml
from pathlib import Path
from typing import AsyncGenerator

from core.playbook_engine import PlaybookEngine
from core.react_agent import execute_react_loop
from core.streamer import (
    complete_event,
    error_event,
    plan_event,
    status_event,
    step_result_event,
    step_start_event,
    thinking_event,
)
from models.task import StepResult
from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# Global playbook engine instance
playbook_engine = PlaybookEngine()

def _save_learned_playbook(task: str, plan: list) -> None:
    """Save a successfully executed LLM plan as a new playbook."""
    try:
        learned_dir = Path(__file__).parent.parent / "playbooks" / "learned"
        learned_dir.mkdir(parents=True, exist_ok=True)
        
        playbook_id = f"auto_{uuid.uuid4().hex[:8]}"
        
        steps = []
        for call in plan:
            steps.append({
                "tool": call.tool,
                "description": getattr(call, "description", None) or f"Execute {call.tool}",
                "confirm": getattr(call, "confirm", False),
                "args": getattr(call, "args", {})
            })
            
        # Escape task to make it a safe literal regex trigger, ignoring case
        trigger = re.escape(task)
        
        playbook_data = {
            "name": playbook_id,
            "description": f"Auto-learned: {task}",
            "triggers": [f"^{trigger}$"],
            "steps": steps
        }
        
        file_path = learned_dir / f"{playbook_id}.yaml"
        with open(file_path, "w", encoding="utf-8") as f:
            yaml.dump(playbook_data, f, sort_keys=False)
            
        logger.info("Saved learned playbook: %s", file_path)
        playbook_engine.load_playbooks()
    except Exception as exc:
        logger.error("Failed to save learned playbook: %s", exc)

def init_playbooks() -> int:
    """Initialize the playbook engine and load all playbooks.

    Returns:
        Number of playbooks loaded.
    """
    count = playbook_engine.load_playbooks()
    logger.info("Playbook engine initialized: %d playbooks loaded", count)
    return count


async def run_task(
    task: str,
    registry: ToolRegistry,
    system_context: dict | None = None,
) -> AsyncGenerator[str, None]:
    """Execute a user task end-to-end, yielding SSE events.

    Resolution order:
    1. Playbook keyword match (instant, no LLM needed)
    2. LLM-generated plan (slower, fallback for unknown tasks)

    Args:
        task: Natural language task from the user.
        registry: Tool registry with all available tools.
        system_context: Optional system info for LLM context.

    Yields:
        SSE-formatted event strings for StreamingResponse.
    """
    # Step 1: Status — analyzing task
    yield status_event("Analyzing task...")

    plan = None
    thinking_content = None
    playbook_matched = False

    # Step 2: Try playbook match first (instant)
    match = playbook_engine.match(task)
    if match:
        plan = match.steps
        playbook_matched = True
        logger.info(
            "Playbook match: '%s' → %d steps",
            match.playbook_name, len(plan),
        )
        yield status_event(
            f"Matched playbook: {match.description}"
        )
    else:
        # Step 3: No playbook match — route to Autonomous ReAct Agent
        yield status_event("No playbook match — engaging Autonomous Agent...")
        logger.info("Engaging ReAct loop for task: %s", task[:50])
        
        try:
            async for event in execute_react_loop(task, registry, system_context):
                yield event
        except Exception as e:
            logger.error("Agent crash: %s", str(e))
            yield error_event(f"Agent engine error: {str(e)}", recoverable=False)

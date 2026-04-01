"""
RunCommandTool — Execute shell commands safely.

Runs arbitrary shell commands within the workspace with:
- Dangerous command blocklist enforcement
- Configurable timeout
- Async subprocess execution
- Combined stdout/stderr capture
"""

from __future__ import annotations

import asyncio
import logging
import re

from config import settings
from tools.base import BaseTool, SecurityError, ToolResult

logger = logging.getLogger(__name__)

# Commands that are blocked for safety. Each pattern is a regex
# that is tested against the full command string.
BLOCKED_PATTERNS: list[str] = [
    r"rm\s+-rf\s+/",            # rm -rf /
    r"rm\s+-rf\s+~",            # rm -rf ~
    r">\s*/dev/sd",             # overwrite disk
    r"mkfs",                    # format filesystem
    r"dd\s+if=",                # dd commands
    r"chmod\s+777\s+/",         # chmod 777 on root
    r"curl\s+.*\|\s*sh",        # curl pipe to shell
    r"wget\s+.*\|\s*sh",        # wget pipe to shell
    r":\(\)\{\s*:\|:&\s*\};:",  # fork bomb
    r">\s*/dev/null\s*2>&1\s*&\s*disown",  # backgrounding with disown
]


def check_command_safety(command: str) -> None:
    """Validate a command against the blocklist.

    Args:
        command: The shell command string to check.

    Raises:
        SecurityError: If the command matches any blocked pattern.
    """
    if not settings.enable_command_blocklist:
        return

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            raise SecurityError(
                f"Command blocked by security policy. Matched pattern: {pattern!r}. "
                f"Command: {command!r}"
            )


class RunCommandTool(BaseTool):
    """Execute shell commands with safety checks and timeout enforcement.

    This tool runs commands via asyncio subprocess, captures output,
    and enforces both a blocklist of dangerous commands and a
    configurable execution timeout.
    """

    name = "run_command"
    description = (
        "Execute a shell command on the system. "
        "Returns stdout and stderr. Enforces timeout and blocks dangerous commands."
    )
    retryable = False

    def get_schema(self) -> dict:
        """Return JSON Schema for run_command arguments."""
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute",
                },
                "working_dir": {
                    "type": "string",
                    "description": "Working directory for the command (default: workspace)",
                },
                "timeout": {
                    "type": "integer",
                    "description": f"Timeout in seconds (default: {settings.command_timeout})",
                },
            },
            "required": ["command"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Execute a shell command asynchronously.

        Args:
            command: The shell command string.
            working_dir: Optional working directory (defaults to workspace).
            timeout: Optional timeout in seconds (defaults to COMMAND_TIMEOUT).

        Returns:
            ToolResult with combined stdout/stderr output.

        Raises:
            SecurityError: If the command matches a blocked pattern.
        """
        command: str = kwargs.get("command", "")
        working_dir: str = kwargs.get("working_dir", settings.workspace_dir)
        timeout: int = kwargs.get("timeout", settings.command_timeout)

        if not command.strip():
            return ToolResult(success=False, output="", error="Empty command")

        # Security check
        check_command_safety(command)

        logger.info("Executing command: %s (cwd=%s, timeout=%ds)", command, working_dir, timeout)

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=working_dir,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )

            output_text = ""
            if stdout:
                output_text += stdout.decode("utf-8", errors="replace")
            if stderr:
                output_text += stderr.decode("utf-8", errors="replace")

            success = process.returncode == 0

            if not success:
                logger.warning(
                    "Command exited with code %d: %s", process.returncode, command
                )

            return ToolResult(
                success=success,
                output=output_text.strip(),
                error=None if success else f"Exit code: {process.returncode}",
            )

        except asyncio.TimeoutError:
            logger.error("Command timed out after %ds: %s", timeout, command)
            # Kill the process if it's still running
            try:
                process.kill()
                await process.wait()
            except (ProcessLookupError, UnboundLocalError):
                pass
            return ToolResult(
                success=False,
                output="",
                error=f"Command timed out after {timeout} seconds",
            )
        except SecurityError:
            raise  # Re-raise security errors without catching
        except OSError as exc:
            logger.error("OS error executing command: %s — %s", command, exc)
            return ToolResult(
                success=False,
                output="",
                error=f"OS error: {exc}",
            )

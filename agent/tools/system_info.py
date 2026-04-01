"""
SystemInfoTool — Read OS, hardware, and runtime information.

Reports:
- Host system info (from host_info.json if available)
- Container environment info as secondary context
- OS name and version
- Available RAM (total and free)
- CPU count and architecture
- Installed language runtimes (python, node, java, go)
- Docker version (if available)
- Disk usage of the workspace directory

This tool is called automatically at agent startup to build context
for the LLM system prompt.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import platform
import shutil
from pathlib import Path

from config import settings
from tools.base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# Path where host info JSON is mounted (from collect_host_info.ps1)
HOST_INFO_PATH = Path("/app/host_info.json")


async def _get_runtime_version(command: str) -> str | None:
    """Try to get a runtime version by running a --version command.

    Args:
        command: The version command to run (e.g., 'python3 --version').

    Returns:
        The version string, or None if the runtime is not installed.
    """
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=5)
        output = (stdout or stderr or b"").decode("utf-8", errors="replace").strip()
        if proc.returncode == 0 and output:
            return output.split("\n")[0]  # First line only
    except (asyncio.TimeoutError, OSError):
        pass
    return None


def _format_host_info(data: dict) -> list[str]:
    """Format host system info from the mounted JSON file.

    Args:
        data: Parsed JSON dict from host_info.json.

    Returns:
        List of formatted info lines.
    """
    lines: list[str] = []

    lines.append("=== Host System Information ===")
    lines.append(f"Hostname: {data.get('hostname', 'unknown')}")
    lines.append(f"Collected at: {data.get('collected_at', 'unknown')}")
    lines.append("")

    # OS
    os_info = data.get("os", {})
    lines.append("=== Operating System ===")
    lines.append(f"OS: {os_info.get('name', 'unknown')}")
    lines.append(f"Version: {os_info.get('version', 'unknown')}")
    lines.append(f"Build: {os_info.get('build', 'unknown')}")
    lines.append(f"Architecture: {os_info.get('arch', 'unknown')}")
    lines.append("")

    # CPU
    cpu_info = data.get("cpu", {})
    lines.append("=== CPU ===")
    lines.append(f"Processor: {cpu_info.get('name', 'unknown')}")
    lines.append(f"Physical cores: {cpu_info.get('cores', 'unknown')}")
    lines.append(f"Logical processors: {cpu_info.get('logical_processors', 'unknown')}")
    lines.append("")

    # Memory
    mem_info = data.get("memory", {})
    lines.append("=== Memory ===")
    total = mem_info.get("total_mb", 0)
    avail = mem_info.get("available_mb", 0)
    lines.append(f"Total RAM: {total} MB ({total // 1024} GB)")
    lines.append(f"Available RAM: {avail} MB ({avail // 1024} GB)")
    lines.append("")

    # Disk
    disk_info = data.get("disk", {})
    lines.append("=== Disk ===")
    lines.append(f"Drive: {disk_info.get('drive', 'unknown')}")
    lines.append(f"Total: {disk_info.get('total_gb', 'unknown')} GB")
    lines.append(f"Used: {disk_info.get('used_gb', 'unknown')} GB")
    lines.append(f"Free: {disk_info.get('free_gb', 'unknown')} GB")
    lines.append("")

    # Runtimes
    runtimes = data.get("runtimes", {})
    lines.append("=== Installed Runtimes ===")
    for name, version in runtimes.items():
        if version:
            lines.append(f"{name}: {version}")
        else:
            lines.append(f"{name}: not installed")

    return lines


class SystemInfoTool(BaseTool):
    """Collect system and environment information.

    Reports host system specs (from host_info.json if available),
    followed by container environment details. Useful for providing
    context to the LLM about the user's actual machine.
    """

    name = "system_info"
    description = (
        "Read system information: OS, RAM, CPU, installed runtimes "
        "(Python, Node, Java, Go), Docker version, and workspace disk usage."
    )
    retryable = False

    def get_schema(self) -> dict:
        """Return JSON Schema for system_info arguments."""
        return {
            "type": "object",
            "properties": {},
            "required": [],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Collect and return system information.

        Reads host info from the mounted JSON file first (real host data),
        then appends container environment details as secondary info.

        Returns:
            ToolResult with formatted system info string.
        """
        info_lines: list[str] = []

        # ── Try to read host system info ──
        host_info_loaded = False
        if HOST_INFO_PATH.exists():
            try:
                raw = HOST_INFO_PATH.read_text(encoding="utf-8")
                host_data = json.loads(raw)
                info_lines.extend(_format_host_info(host_data))
                host_info_loaded = True
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Failed to read host info: %s", exc)

        # ── Container / fallback info ──
        if host_info_loaded:
            info_lines.append("")
            info_lines.append("=== Container Environment ===")
        else:
            info_lines.append(
                "⚠ Host info not available (run collect_host_info.ps1 first)"
            )
            info_lines.append("Showing container environment instead:")
            info_lines.append("")

        # OS
        if not host_info_loaded:
            info_lines.append("=== Operating System ===")
        info_lines.append(
            f"Container OS: {platform.system()} {platform.release()}"
        )
        if not host_info_loaded:
            info_lines.append(f"Platform: {platform.platform()}")
            info_lines.append(f"Architecture: {platform.machine()}")
        info_lines.append("")

        # CPU (container view)
        if not host_info_loaded:
            info_lines.append("=== CPU ===")
        cpu_count = os.cpu_count() or 0
        info_lines.append(f"Container CPU cores: {cpu_count}")
        info_lines.append("")

        # Memory (container view)
        if not host_info_loaded:
            info_lines.append("=== Memory ===")
        try:
            if os.path.exists("/proc/meminfo"):
                with open("/proc/meminfo", "r") as f:
                    meminfo = f.read()
                for line in meminfo.splitlines():
                    if line.startswith("MemTotal:"):
                        total_kb = int(line.split()[1])
                        info_lines.append(f"Container RAM total: {total_kb // 1024} MB")
                    elif line.startswith("MemAvailable:"):
                        avail_kb = int(line.split()[1])
                        info_lines.append(
                            f"Container RAM available: {avail_kb // 1024} MB"
                        )
            else:
                info_lines.append("Container memory info: not available")
        except (OSError, ValueError) as exc:
            info_lines.append(f"Container memory info: error ({exc})")
        info_lines.append("")

        # Runtimes (container)
        if not host_info_loaded:
            info_lines.append("=== Installed Runtimes ===")
            runtimes = {
                "Python": "python3 --version",
                "Node.js": "node --version",
                "Java": "java -version 2>&1 | head -1",
                "Go": "go version",
            }
            for name, cmd in runtimes.items():
                version = await _get_runtime_version(cmd)
                if version:
                    info_lines.append(f"{name}: {version}")
                else:
                    info_lines.append(f"{name}: not installed")
            info_lines.append("")

            # Docker
            info_lines.append("=== Docker ===")
            docker_version = await _get_runtime_version("docker --version")
            if docker_version:
                info_lines.append(f"Docker: {docker_version}")
            else:
                info_lines.append("Docker: not installed")
            info_lines.append("")

        # ── Workspace Disk Usage ──
        info_lines.append("=== Workspace ===")
        info_lines.append(f"Path: {settings.workspace_dir}")
        try:
            usage = shutil.disk_usage(settings.workspace_dir)
            total_gb = usage.total / (1024 ** 3)
            free_gb = usage.free / (1024 ** 3)
            used_gb = usage.used / (1024 ** 3)
            info_lines.append(f"Disk total: {total_gb:.1f} GB")
            info_lines.append(f"Disk used: {used_gb:.1f} GB")
            info_lines.append(f"Disk free: {free_gb:.1f} GB")
        except OSError:
            info_lines.append("Disk usage: unavailable")

        output = "\n".join(info_lines)
        logger.info("Collected system information (host_info=%s)", host_info_loaded)
        return ToolResult(success=True, output=output)

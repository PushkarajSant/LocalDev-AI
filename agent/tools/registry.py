"""
Tool registry — central catalog of all available tools.

The registry provides:
- Registration and lookup of tool instances
- Schema export for LLM prompt injection
- Tool listing for the /api/tools endpoint

All tools are auto-registered on module import via register_all_tools().
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.base import BaseTool

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Central registry for all available tools.

    Usage:
        registry = ToolRegistry()
        registry.register(RunCommandTool())
        tool = registry.get("run_command")
        schemas = registry.get_all_schemas()
    """

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance.

        Args:
            tool: An instance of a BaseTool subclass.

        Raises:
            ValueError: If a tool with the same name is already registered.
        """
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered")
        self._tools[tool.name] = tool
        logger.info("Registered tool: %s", tool.name)

    def get(self, name: str) -> BaseTool | None:
        """Look up a tool by name.

        Args:
            name: The tool identifier.

        Returns:
            The tool instance, or None if not found.
        """
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, str]]:
        """List all registered tools with their names and descriptions.

        Returns:
            List of dicts with 'name' and 'description' keys.
        """
        return [
            {"name": t.name, "description": t.description}
            for t in self._tools.values()
        ]

    def get_all_schemas(self) -> list[dict]:
        """Get JSON schemas for all registered tools.

        Returns:
            List of dicts, each with 'name', 'description', and 'parameters' keys.
        """
        schemas = []
        for tool in self._tools.values():
            schemas.append({
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.get_schema(),
            })
        return schemas

    def get_schema_as_prompt_string(self) -> str:
        """Render all tool schemas as a formatted JSON string for LLM prompt injection.

        Returns:
            A pretty-printed JSON string of all tool schemas.
        """
        return json.dumps(self.get_all_schemas(), indent=2)

    def get_tool_names(self) -> list[str]:
        """Return a list of all registered tool names."""
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools


def register_all_tools(registry: ToolRegistry) -> None:
    """Auto-register all built-in tools.

    This function imports and instantiates every tool class,
    then registers them with the provided registry.

    Args:
        registry: The ToolRegistry to populate.
    """
    from tools.run_command import RunCommandTool
    from tools.file_ops import FileOpsTool
    from tools.package_installer import PackageInstallerTool
    from tools.project_scaffold import ProjectScaffoldTool
    from tools.doc_generator import DocGeneratorTool
    from tools.system_info import SystemInfoTool
    from tools.search_web import WebSearchTool

    tools = [
        RunCommandTool(),
        FileOpsTool(),
        PackageInstallerTool(),
        ProjectScaffoldTool(),
        DocGeneratorTool(),
        SystemInfoTool(),
        WebSearchTool(),
    ]

    for tool in tools:
        registry.register(tool)

    logger.info("Registered %d tools", len(registry))

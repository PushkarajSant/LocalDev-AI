"""
FileOpsTool — Create, read, write, and manage files and directories.

All operations are sandboxed to WORKSPACE_DIR. Any attempt to access
paths outside the workspace will raise SecurityError.

Supported operations:
- create_file: Create a file with content (auto-creates parent dirs)
- read_file: Read and return file content
- append_file: Append content to an existing file
- create_directory: Create a directory tree (mkdir -p equivalent)
- list_directory: Return a formatted directory listing (max 3 levels)
- delete_file: Delete a single file (not directories)
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from config import settings
from tools.base import BaseTool, SecurityError, ToolResult

logger = logging.getLogger(__name__)


def _resolve_safe_path(requested_path: str) -> Path:
    """Resolve a path and ensure it sits within WORKSPACE_DIR.

    Args:
        requested_path: The path to resolve.

    Returns:
        The resolved, validated Path object.

    Raises:
        SecurityError: If the resolved path is outside the allowed workspace.
    """
    workspace = Path(settings.workspace_dir).resolve()

    import re
    # If the user passes Windows styled drive letters, strip them out 
    # since F:\ is now exactly the root of our /workspace mount
    if re.match(r'^[a-zA-Z]:[\\/]', requested_path):
        requested_path = re.sub(r'^[a-zA-Z]:[\\/]', '/', requested_path)
        requested_path = requested_path.replace('\\', '/')

    # If the path is relative, resolve it relative to the workspace
    target = Path(requested_path)
    if not target.is_absolute():
        target = workspace / target
    
    # Ensure it's still treated as part of workspace if they passed an absolute path
    if str(target).startswith('/') and not str(target).startswith(str(workspace)):
        target = workspace / str(target).lstrip('/')
        
    target = target.resolve()

    # Security check: ensure the path is within the workspace
    if settings.sandbox_workspace:
        if not _is_path_under(target, workspace):
            raise SecurityError(
                f"Path '{requested_path}' resolves to '{target}', which is outside "
                f"the workspace '{workspace}'. Access denied."
            )

    return target


def _is_path_under(path: Path, root: Path) -> bool:
    """Check if a path is under a given root directory."""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _format_tree(directory: Path, prefix: str = "", max_depth: int = 3, current_depth: int = 0) -> str:
    """Generate a formatted directory tree string.

    Args:
        directory: Root directory to list.
        prefix: Current line prefix for indentation.
        max_depth: Maximum depth to recurse.
        current_depth: Current recursion depth.

    Returns:
        A formatted string representing the directory tree.
    """
    if current_depth >= max_depth:
        return ""

    lines: list[str] = []
    try:
        entries = sorted(directory.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
    except PermissionError:
        return f"{prefix}[permission denied]\n"

    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        connector = "└── " if is_last else "├── "
        suffix = "/" if entry.is_dir() else f"  ({_human_size(entry.stat().st_size)})"

        lines.append(f"{prefix}{connector}{entry.name}{suffix}")

        if entry.is_dir():
            extension = "    " if is_last else "│   "
            subtree = _format_tree(entry, prefix + extension, max_depth, current_depth + 1)
            if subtree:
                lines.append(subtree.rstrip("\n"))

    return "\n".join(lines)


def _human_size(size_bytes: int) -> str:
    """Convert bytes to human-readable file size."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f}{unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f}TB"


class FileOpsTool(BaseTool):
    """Perform file and directory operations within the sandboxed workspace.

    All paths must resolve within WORKSPACE_DIR. Supports create, read,
    append, delete files and create/list directories.
    """

    name = "file_ops"
    description = (
        "Perform file operations: create_file, read_file, append_file, "
        "create_directory, list_directory, delete_file. "
        "All paths are sandboxed to the workspace directory."
    )
    retryable = False

    def get_schema(self) -> dict:
        """Return JSON Schema for file_ops arguments."""
        return {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": [
                        "create_file",
                        "read_file",
                        "append_file",
                        "create_directory",
                        "list_directory",
                        "delete_file",
                        "delete_directory",
                    ],
                    "description": "The file operation to perform",
                },
                "path": {
                    "type": "string",
                    "description": "Target file or directory path (relative to workspace or absolute)",
                },
                "content": {
                    "type": "string",
                    "description": "File content (for create_file and append_file)",
                },
            },
            "required": ["operation", "path"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Execute a file operation.

        Args:
            operation: One of the supported operation names.
            path: Target file/directory path.
            content: File content (required for create_file, append_file).

        Returns:
            ToolResult with operation outcome.
        """
        operation: str = kwargs.get("operation", "")
        path_str: str = kwargs.get("path", "")
        content: str = kwargs.get("content", "")

        if not operation or not path_str:
            return ToolResult(
                success=False, output="", error="Both 'operation' and 'path' are required"
            )

        dispatch = {
            "create_file": self._create_file,
            "read_file": self._read_file,
            "append_file": self._append_file,
            "create_directory": self._create_directory,
            "list_directory": self._list_directory,
            "delete_file": self._delete_file,
            "delete_directory": self._delete_directory,
        }

        handler = dispatch.get(operation)
        if handler is None:
            return ToolResult(
                success=False,
                output="",
                error=f"Unknown operation '{operation}'. Valid: {list(dispatch.keys())}",
            )

        try:
            target = _resolve_safe_path(path_str)
            return await handler(target, content)
        except SecurityError as exc:
            logger.warning("Security violation in file_ops: %s", exc)
            raise

    async def _create_file(self, target: Path, content: str) -> ToolResult:
        """Create a file with the given content, auto-creating parent directories."""
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        logger.info("Created file: %s (%d bytes)", target, len(content))
        return ToolResult(
            success=True,
            output=f"Created file: {target} ({len(content)} bytes)",
        )

    async def _read_file(self, target: Path, _content: str) -> ToolResult:
        """Read and return the contents of a file."""
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"File not found: {target}")
        text = target.read_text(encoding="utf-8", errors="replace")
        logger.info("Read file: %s (%d bytes)", target, len(text))
        return ToolResult(success=True, output=text)

    async def _append_file(self, target: Path, content: str) -> ToolResult:
        """Append content to an existing file."""
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"File not found: {target}")
        with open(target, "a", encoding="utf-8") as f:
            f.write(content)
        logger.info("Appended to file: %s (%d bytes added)", target, len(content))
        return ToolResult(
            success=True,
            output=f"Appended {len(content)} bytes to {target}",
        )

    async def _create_directory(self, target: Path, _content: str) -> ToolResult:
        """Create a directory tree (equivalent to mkdir -p)."""
        target.mkdir(parents=True, exist_ok=True)
        logger.info("Created directory: %s", target)
        return ToolResult(success=True, output=f"Created directory: {target}")

    async def _list_directory(self, target: Path, _content: str) -> ToolResult:
        """List directory contents as a formatted tree (max 3 levels deep)."""
        if not target.is_dir():
            return ToolResult(
                success=False, output="", error=f"Directory not found: {target}"
            )
        tree = f"{target.name}/\n{_format_tree(target)}"
        logger.info("Listed directory: %s", target)
        return ToolResult(success=True, output=tree)

    async def _delete_file(self, target: Path, _content: str) -> ToolResult:
        """Delete a single file (not a directory)."""
        if not target.is_file():
            return ToolResult(
                success=False, output="", error=f"File not found or is a directory: {target}"
            )
        file_size = target.stat().st_size
        target.unlink()
        logger.info("Deleted file: %s (%d bytes)", target, file_size)
        return ToolResult(
            success=True,
            output=f"Deleted file: {target} ({_human_size(file_size)})",
        )

    async def _delete_directory(self, target: Path, _content: str) -> ToolResult:
        """Delete a directory and all its contents."""
        if not target.is_dir():
            return ToolResult(
                success=False, output="", error=f"Directory not found: {target}"
            )
        import shutil
        shutil.rmtree(target)
        logger.info("Deleted directory: %s", target)
        return ToolResult(
            success=True,
            output=f"Deleted directory: {target}",
        )
        file_size = target.stat().st_size
        target.unlink()
        logger.info("Deleted file: %s (%d bytes)", target, file_size)
        return ToolResult(
            success=True,
            output=f"Deleted file: {target} ({_human_size(file_size)})",
        )

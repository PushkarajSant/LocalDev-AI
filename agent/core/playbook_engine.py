"""
Playbook Engine — Template-based task execution.

Instead of asking the LLM to generate plans from scratch, the playbook
engine matches user requests against pre-defined YAML playbooks using
keyword/regex matching. This provides:
- Instant response for known tasks (no LLM required)
- Reliable, pre-tested command sequences
- Parameter extraction from natural language

Resolution order:
1. Keyword match (instant) — regex patterns against playbook triggers
2. LLM fallback (slower) — only for unknown tasks

Each playbook YAML defines:
- name: unique identifier
- description: what it does
- triggers: list of keyword/regex patterns
- params: extractable parameters
- steps: tool calls to execute
- templates: optional file content templates
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

import yaml

from models.task import ToolCall

logger = logging.getLogger(__name__)

# Directory where playbook YAML files live
PLAYBOOKS_DIR = Path(__file__).parent.parent / "playbooks"


class PlaybookMatch:
    """Result of matching a user task against a playbook."""

    def __init__(
        self,
        playbook_name: str,
        description: str,
        steps: list[ToolCall],
        matched_trigger: str,
        params: dict[str, str],
    ):
        self.playbook_name = playbook_name
        self.description = description
        self.steps = steps
        self.matched_trigger = matched_trigger
        self.params = params


class Playbook:
    """A single loaded playbook definition."""

    def __init__(self, data: dict, source_file: str):
        self.name: str = data["name"]
        self.description: str = data.get("description", "")
        self.triggers: list[str] = data.get("triggers", [])
        self.params: list[dict] = data.get("params", [])
        self.steps: list[dict] = data.get("steps", [])
        self.templates: dict[str, str] = data.get("templates", {})
        self.source_file = source_file

        # Pre-compile trigger patterns for fast matching
        self._compiled_triggers: list[tuple[str, re.Pattern]] = []
        for trigger in self.triggers:
            try:
                pattern = re.compile(trigger, re.IGNORECASE)
                self._compiled_triggers.append((trigger, pattern))
            except re.error:
                # Treat as a plain keyword match if not valid regex
                escaped = re.escape(trigger)
                pattern = re.compile(escaped, re.IGNORECASE)
                self._compiled_triggers.append((trigger, pattern))

    def match(self, task: str) -> tuple[bool, str]:
        """Check if a user task matches any trigger.

        Args:
            task: The user's natural language task.

        Returns:
            Tuple of (matched: bool, matched_trigger: str).
        """
        for trigger_str, pattern in self._compiled_triggers:
            if pattern.search(task):
                return True, trigger_str
        return False, ""

    def extract_params(self, task: str) -> dict[str, str]:
        """Extract parameter values from the user's task text.

        Uses the param definitions to find values via regex or defaults.

        Args:
            task: The user's task text.

        Returns:
            Dict of param_name -> extracted_value.
        """
        extracted: dict[str, str] = {}

        for param_def in self.params:
            name = param_def["name"]
            pattern = param_def.get("pattern")
            default = param_def.get("default", "")

            if pattern:
                match = re.search(pattern, task, re.IGNORECASE)
                if match:
                    # Use first capturing group if available, else full match
                    val = match.group(1) if match.lastindex else match.group(0)
                    extracted[name] = val.strip("'\" ")
                    continue

            # Try common extraction patterns based on param name
            val = self._smart_extract(name, task, default)
            extracted[name] = val.strip("'\" ") if isinstance(val, str) else val

        return extracted

    def _smart_extract(self, param_name: str, task: str, default: str) -> str:
        """Smart parameter extraction based on common naming conventions."""
        task_lower = task.lower()

        # Namespace extraction
        if param_name == "namespace":
            ns_match = re.search(
                r'(?:namespace|ns)\s+(\S+)', task, re.IGNORECASE
            )
            if ns_match:
                return ns_match.group(1)
            if "-n " in task:
                n_match = re.search(r'-n\s+(\S+)', task)
                if n_match:
                    return n_match.group(1)
            return default or "--all-namespaces"

        # Name extraction (pod name, deployment name, etc.)
        if param_name in ("name", "pod", "deployment", "service"):
            # Look for the last unmatched word that's not a keyword
            keywords = {
                "get", "list", "show", "describe", "delete", "logs",
                "pod", "pods", "deployment", "deployments", "service",
                "services", "node", "nodes", "the", "a", "an", "my",
                "from", "in", "of", "for", "all", "kubectl", "please",
                "scale", "restart", "rollout", "namespace",
            }
            words = task.split()
            candidates = [w for w in words if w.lower() not in keywords and not w.startswith("-")]
            if candidates:
                return candidates[-1]
            return default

        # Image extraction
        if param_name == "image":
            img_match = re.search(
                r'(?:image\s+)?([a-zA-Z0-9._/-]+(?::[a-zA-Z0-9._-]+)?)',
                task, re.IGNORECASE
            )
            if img_match:
                candidate = img_match.group(1)
                if "/" in candidate or ":" in candidate:
                    return candidate
            return default

        # Number extraction (replicas, port, etc.)
        if param_name in ("replicas", "port", "count"):
            num_match = re.search(r'(\d+)', task)
            if num_match:
                return num_match.group(1)
            return default

        # Path extraction
        if param_name in ("path", "file", "directory", "dir", "folder"):
            # Map common host directory references to unified /workspace paths
            host_mappings = {
                r'(?:my\s+)?host\s*(?:directory|folder|dir)?': '/workspace',
                r'(?:my\s+)?downloads?\s*(?:folder|directory|dir)?': '/workspace/Downloads',
                r'(?:my\s+)?documents?\s*(?:folder|directory|dir)?': '/workspace/Documents',
                r'(?:my\s+)?desktop\s*(?:folder|directory|dir)?': '/workspace/Desktop',
                r'(?:my\s+)?pictures?\s*(?:folder|directory|dir)?': '/workspace/Pictures',
                r'(?:my\s+)?videos?\s*(?:folder|directory|dir)?': '/workspace/Videos',
                r'(?:my\s+)?music\s*(?:folder|directory|dir)?': '/workspace/Music',
                r'home\s*(?:folder|directory|dir)?': '/workspace',
            }
            for pattern, mapped_path in host_mappings.items():
                if re.search(pattern, task, re.IGNORECASE):
                    return mapped_path

            # Look for quoted paths
            quoted = re.search(r'["\']([^"\']+)["\']', task)
            if quoted:
                return quoted.group(1)
            # Look for paths with slashes
            path_match = re.search(r'(/[\w/.-]+)', task)
            if path_match:
                return path_match.group(1)
            return default

        # Filename extraction
        if param_name in ("filename", "file_name"):
            # Look for something.ext pattern
            file_match = re.search(r'(\S+\.\S+)', task)
            if file_match:
                return file_match.group(1)
            return default

        # Content extraction
        if param_name == "content":
            # Look for quoted content
            quoted = re.search(r'["\']([^"\']+)["\']', task)
            if quoted:
                return quoted.group(1)
            return default

        # Extension extraction
        if param_name == "extension":
            ext_match = re.search(r'\.(\w+)', task)
            if ext_match:
                return ext_match.group(1)
            return default

        return default

    def build_steps(self, params: dict[str, str]) -> list[ToolCall]:
        """Convert playbook steps into ToolCall objects with parameters filled in.

        Args:
            params: Extracted parameters to fill into step templates.

        Returns:
            List of ToolCall objects ready for execution.
        """
        tool_calls: list[ToolCall] = []

        for step_def in self.steps:
            tool_name = step_def["tool"]
            raw_args = step_def.get("args", {})
            confirm = step_def.get("confirm", False)
            description = step_def.get("description", f"Execute {tool_name}")

            # Substitute parameters into argument values
            resolved_args: dict[str, Any] = {}
            for key, value in raw_args.items():
                if isinstance(value, str):
                    resolved = value
                    for param_name, param_value in params.items():
                        resolved = resolved.replace(f"{{{param_name}}}", param_value)
                    resolved_args[key] = resolved
                else:
                    resolved_args[key] = value

            # Substitute params into description
            for param_name, param_value in params.items():
                description = description.replace(f"{{{param_name}}}", param_value)

            # Handle template content
            template_key = step_def.get("template_key")
            if template_key and template_key in self.templates:
                content = self.templates[template_key]
                for param_name, param_value in params.items():
                    content = content.replace(f"{{{param_name}}}", param_value)
                resolved_args["content"] = content

            tool_calls.append(ToolCall(
                tool=tool_name,
                args=resolved_args,
                confirm=confirm,
                description=description,
            ))

        return tool_calls


class PlaybookEngine:
    """Loads and matches playbooks against user tasks."""

    def __init__(self):
        self._playbooks: list[Playbook] = []

    def load_playbooks(self, directory: Path | None = None) -> int:
        """Load all YAML playbooks from the playbooks directory.

        Args:
            directory: Override directory (for testing). Defaults to PLAYBOOKS_DIR.

        Returns:
            Number of playbooks loaded.
        """
        playbook_dir = directory or PLAYBOOKS_DIR

        if not playbook_dir.is_dir():
            logger.warning("Playbooks directory not found: %s", playbook_dir)
            return 0

        self._playbooks = []
        count = 0

        for yaml_file in sorted(playbook_dir.rglob("*.yaml")):
            try:
                with open(yaml_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)

                if not data or "name" not in data:
                    logger.warning("Skipping invalid playbook: %s", yaml_file)
                    continue

                playbook = Playbook(data, str(yaml_file))
                self._playbooks.append(playbook)
                count += 1
                logger.debug("Loaded playbook: %s from %s", playbook.name, yaml_file)

            except (yaml.YAMLError, KeyError) as exc:
                logger.error("Error loading playbook %s: %s", yaml_file, exc)

        logger.info("Loaded %d playbooks from %s", count, playbook_dir)
        return count

    def match(self, task: str) -> PlaybookMatch | None:
        """Try to match a user task against loaded playbooks.

        Args:
            task: The user's natural language task.

        Returns:
            PlaybookMatch if a match is found, None otherwise.
        """
        for playbook in self._playbooks:
            matched, trigger = playbook.match(task)
            if matched:
                params = playbook.extract_params(task)
                steps = playbook.build_steps(params)

                logger.info(
                    "Playbook matched: '%s' (trigger: '%s', params: %s)",
                    playbook.name, trigger, params,
                )

                return PlaybookMatch(
                    playbook_name=playbook.name,
                    description=playbook.description,
                    steps=steps,
                    matched_trigger=trigger,
                    params=params,
                )

        logger.debug("No playbook matched for task: %s", task[:100])
        return None

    @property
    def playbook_count(self) -> int:
        """Number of loaded playbooks."""
        return len(self._playbooks)

    def list_playbooks(self) -> list[dict[str, str]]:
        """List all loaded playbooks with their names and descriptions."""
        return [
            {"name": p.name, "description": p.description}
            for p in self._playbooks
        ]

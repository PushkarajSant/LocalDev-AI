"""
DocGeneratorTool — Generate documentation for projects.

Scans a target directory, detects the language/framework from file
extensions and config files, and generates comprehensive Markdown
documentation (README, API docs, or changelogs).
"""

from __future__ import annotations

import json
import logging
import os
from collections import Counter
from pathlib import Path

from config import settings
from tools.base import BaseTool, ToolResult
from tools.file_ops import _resolve_safe_path

logger = logging.getLogger(__name__)

# File extension to language mapping
EXTENSION_MAP: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "React (JSX)",
    ".tsx": "React (TSX)",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".rb": "Ruby",
    ".php": "PHP",
    ".tf": "Terraform (HCL)",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".sh": "Shell",
    ".css": "CSS",
    ".html": "HTML",
    ".md": "Markdown",
}

# Config files that indicate a specific framework
FRAMEWORK_INDICATORS: dict[str, str] = {
    "requirements.txt": "Python (pip)",
    "setup.py": "Python (setuptools)",
    "pyproject.toml": "Python (modern)",
    "package.json": "Node.js",
    "Cargo.toml": "Rust",
    "go.mod": "Go",
    "Gemfile": "Ruby",
    "composer.json": "PHP",
    "pom.xml": "Java (Maven)",
    "build.gradle": "Java (Gradle)",
    "Dockerfile": "Docker",
    "docker-compose.yml": "Docker Compose",
    "main.tf": "Terraform",
    "Makefile": "Make",
}


def _scan_project(directory: Path) -> dict:
    """Scan a project directory and collect metadata.

    Args:
        directory: The project root to scan.

    Returns:
        Dict with keys: files, extensions, frameworks, total_lines, total_files.
    """
    extensions: Counter = Counter()
    frameworks: list[str] = []
    files_by_type: dict[str, list[str]] = {}
    total_lines = 0
    total_files = 0

    for root, _dirs, filenames in os.walk(directory):
        # Skip hidden dirs and common non-source dirs
        rel_root = Path(root).relative_to(directory)
        parts = rel_root.parts
        if any(p.startswith(".") or p in ("node_modules", "__pycache__", ".git", "venv", ".venv") for p in parts):
            continue

        for filename in filenames:
            filepath = Path(root) / filename
            ext = filepath.suffix.lower()

            # Track frameworks from config files
            if filename in FRAMEWORK_INDICATORS:
                frameworks.append(FRAMEWORK_INDICATORS[filename])

            # Track file extensions
            if ext in EXTENSION_MAP:
                lang = EXTENSION_MAP[ext]
                extensions[lang] += 1
                files_by_type.setdefault(lang, []).append(
                    str(filepath.relative_to(directory))
                )

            # Count lines
            try:
                with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                    total_lines += sum(1 for _ in f)
            except (OSError, UnicodeDecodeError):
                pass

            total_files += 1

    return {
        "files_by_type": files_by_type,
        "extensions": dict(extensions.most_common()),
        "frameworks": list(set(frameworks)),
        "total_lines": total_lines,
        "total_files": total_files,
    }


def _read_requirements(directory: Path) -> list[str]:
    """Read Python requirements.txt if it exists."""
    req_file = directory / "requirements.txt"
    if req_file.is_file():
        lines = req_file.read_text(encoding="utf-8").strip().splitlines()
        return [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    return []


def _read_package_json(directory: Path) -> dict | None:
    """Read Node.js package.json if it exists."""
    pkg_file = directory / "package.json"
    if pkg_file.is_file():
        try:
            return json.loads(pkg_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
    return None


def _generate_readme(project_name: str, directory: Path, scan: dict) -> str:
    """Generate a comprehensive README.md from scan results."""
    sections: list[str] = []

    # Header
    sections.append(f"# {project_name}\n")
    sections.append("> Auto-generated documentation by LocalDev AI\n")

    # Tech stack
    if scan["frameworks"] or scan["extensions"]:
        sections.append("## Tech Stack\n")
        if scan["frameworks"]:
            sections.append("**Frameworks & Tools:**")
            for fw in scan["frameworks"]:
                sections.append(f"- {fw}")
            sections.append("")
        if scan["extensions"]:
            sections.append("**Languages:**")
            for lang, count in scan["extensions"].items():
                sections.append(f"- {lang}: {count} file(s)")
            sections.append("")

    # Project stats
    sections.append("## Project Statistics\n")
    sections.append(f"- **Total files:** {scan['total_files']}")
    sections.append(f"- **Total lines of code:** {scan['total_lines']:,}")
    sections.append("")

    # Setup instructions
    sections.append("## Setup\n")
    requirements = _read_requirements(directory)
    pkg_json = _read_package_json(directory)

    if requirements:
        sections.append("### Python\n")
        sections.append("```bash")
        sections.append("python -m venv venv")
        sections.append("source venv/bin/activate  # Linux/macOS")
        sections.append("pip install -r requirements.txt")
        sections.append("```\n")
        sections.append("**Dependencies:**")
        for req in requirements:
            sections.append(f"- `{req}`")
        sections.append("")

    if pkg_json:
        sections.append("### Node.js\n")
        sections.append("```bash")
        sections.append("npm install")
        sections.append("```\n")
        if "scripts" in pkg_json:
            sections.append("**Available scripts:**")
            for script_name, script_cmd in pkg_json["scripts"].items():
                sections.append(f"- `npm run {script_name}` — {script_cmd}")
            sections.append("")
        if "dependencies" in pkg_json:
            sections.append("**Dependencies:**")
            for dep, ver in pkg_json["dependencies"].items():
                sections.append(f"- `{dep}` ({ver})")
            sections.append("")

    if not requirements and not pkg_json:
        sections.append("Refer to framework-specific documentation for setup instructions.\n")

    # Usage
    sections.append("## Usage\n")
    sections.append("```bash")
    sections.append("# Add usage examples here")
    sections.append("```\n")

    # Contributing
    sections.append("## Contributing\n")
    sections.append("1. Fork the repository")
    sections.append("2. Create a feature branch: `git checkout -b feature/my-feature`")
    sections.append("3. Commit changes: `git commit -m 'Add my feature'`")
    sections.append("4. Push to branch: `git push origin feature/my-feature`")
    sections.append("5. Open a Pull Request\n")

    # License
    sections.append("## License\n")
    sections.append("MIT License\n")

    return "\n".join(sections)


class DocGeneratorTool(BaseTool):
    """Generate documentation for projects by scanning directory structure.

    Detects languages, frameworks, and dependencies to produce
    comprehensive README files. All paths are sandboxed to the workspace.
    """

    name = "doc_generator"
    description = (
        "Generate documentation (README, API docs) for a project by scanning "
        "its directory structure and detecting the tech stack."
    )
    retryable = False

    def get_schema(self) -> dict:
        """Return JSON Schema for doc_generator arguments."""
        return {
            "type": "object",
            "properties": {
                "target_path": {
                    "type": "string",
                    "description": "Path to the project directory to document",
                },
                "doc_type": {
                    "type": "string",
                    "enum": ["readme", "api-docs", "changelog"],
                    "description": "Type of documentation to generate",
                },
            },
            "required": ["target_path"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Generate documentation for a project.

        Args:
            target_path: Path to the project to document.
            doc_type: Type of doc to generate (default: readme).

        Returns:
            ToolResult with the generated documentation content.
        """
        target_str: str = kwargs.get("target_path", "")
        doc_type: str = kwargs.get("doc_type", "readme")

        if not target_str:
            return ToolResult(success=False, output="", error="'target_path' is required")

        target = _resolve_safe_path(target_str)

        if not target.is_dir():
            return ToolResult(
                success=False, output="",
                error=f"Directory not found: {target}",
            )

        # Scan the project
        scan = _scan_project(target)
        project_name = target.name

        logger.info(
            "Scanned project '%s': %d files, %d lines",
            project_name, scan["total_files"], scan["total_lines"],
        )

        if doc_type == "readme":
            content = _generate_readme(project_name, target, scan)
            output_file = target / "README.md"
            output_file.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"Generated README.md at {output_file}\n\n{content}",
            )

        elif doc_type == "api-docs":
            # Generate basic API documentation based on detected files
            content = f"# {project_name} API Documentation\n\n"
            content += "> Auto-generated by LocalDev AI\n\n"
            content += "## Endpoints\n\n"
            content += "Document your API endpoints here.\n\n"
            content += "## Models\n\n"
            content += "Document your data models here.\n"
            output_file = target / "API.md"
            output_file.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"Generated API.md at {output_file}\n\n{content}",
            )

        elif doc_type == "changelog":
            content = f"# {project_name} Changelog\n\n"
            content += "All notable changes to this project will be documented here.\n\n"
            content += "## [Unreleased]\n\n"
            content += "### Added\n- Initial project setup\n\n"
            content += "### Changed\n\n"
            content += "### Fixed\n"
            output_file = target / "CHANGELOG.md"
            output_file.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"Generated CHANGELOG.md at {output_file}\n\n{content}",
            )

        return ToolResult(
            success=False, output="",
            error=f"Unknown doc_type: '{doc_type}'. Valid: readme, api-docs, changelog",
        )

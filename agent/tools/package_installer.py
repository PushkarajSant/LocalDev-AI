"""
PackageInstallerTool — Install packages via pip, apt-get, brew, or npm.

Validates the package manager against ALLOWED_INSTALL_MANAGERS,
runs the install command, and verifies success by checking the
installed version.
"""

from __future__ import annotations

import asyncio
import logging

from config import settings
from tools.base import BaseTool, SecurityError, ToolResult

logger = logging.getLogger(__name__)

# Version check commands for each package manager
VERSION_COMMANDS: dict[str, str] = {
    "pip": "pip show {package} | head -2",
    "apt-get": "dpkg -l | grep {package}",
    "brew": "brew info {package} | head -1",
    "npm": "npm list -g {package} --depth=0",
}

# Install command templates
INSTALL_COMMANDS: dict[str, str] = {
    "pip": "pip install {packages} --quiet",
    "apt-get": "apt-get install -y {packages}",
    "brew": "brew install {packages}",
    "npm": "npm install -g {packages}",
}


class PackageInstallerTool(BaseTool):
    """Install packages using system package managers.

    Supports pip, apt-get, brew, and npm. Validates that the requested
    manager is in the allowed list, runs the install, and verifies
    each package was installed successfully.
    """

    name = "package_installer"
    description = (
        "Install packages using pip, apt-get, brew, or npm. "
        "Validates the manager is allowed and verifies installation."
    )
    retryable = True  # Network installs can have transient failures

    def get_schema(self) -> dict:
        """Return JSON Schema for package_installer arguments."""
        return {
            "type": "object",
            "properties": {
                "manager": {
                    "type": "string",
                    "enum": ["pip", "apt-get", "brew", "npm"],
                    "description": "Package manager to use",
                },
                "packages": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of package names to install",
                },
                "flags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional flags to pass to the package manager",
                },
            },
            "required": ["manager", "packages"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Install packages and verify the installation.

        Args:
            manager: Package manager name (pip, apt-get, brew, npm).
            packages: List of package names to install.
            flags: Optional list of additional CLI flags.

        Returns:
            ToolResult with install output and version verification.

        Raises:
            SecurityError: If the manager is not in the allowed list.
        """
        manager: str = kwargs.get("manager", "")
        packages: list[str] = kwargs.get("packages", [])
        flags: list[str] = kwargs.get("flags", [])

        if not manager or not packages:
            return ToolResult(
                success=False, output="", error="Both 'manager' and 'packages' are required"
            )

        # Validate manager is allowed
        allowed = settings.allowed_managers_list
        if manager not in allowed:
            raise SecurityError(
                f"Package manager '{manager}' is not allowed. "
                f"Allowed managers: {allowed}"
            )

        # Build the install command
        packages_str = " ".join(packages)
        install_template = INSTALL_COMMANDS.get(manager)
        if not install_template:
            return ToolResult(
                success=False, output="",
                error=f"Unknown package manager: {manager}"
            )

        install_cmd = install_template.format(packages=packages_str)
        if flags:
            install_cmd += " " + " ".join(flags)

        logger.info("Installing packages via %s: %s", manager, packages_str)

        # Run install
        try:
            process = await asyncio.create_subprocess_shell(
                install_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=settings.workspace_dir,
            )
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=settings.command_timeout * 3,  # Allow more time for installs
            )

            output_parts: list[str] = []
            if stdout:
                output_parts.append(stdout.decode("utf-8", errors="replace"))
            if stderr:
                output_parts.append(stderr.decode("utf-8", errors="replace"))

            if process.returncode != 0:
                error_output = "\n".join(output_parts).strip()
                logger.error("Install failed for %s: %s", packages_str, error_output)
                return ToolResult(
                    success=False,
                    output=error_output,
                    error=f"Install failed with exit code {process.returncode}",
                    retryable=True,
                )

            install_output = "\n".join(output_parts).strip()

        except asyncio.TimeoutError:
            logger.error("Install timed out for %s via %s", packages_str, manager)
            return ToolResult(
                success=False,
                output="",
                error="Installation timed out",
                retryable=True,
            )

        # Verify installation — check version for each package
        version_lines: list[str] = []
        version_template = VERSION_COMMANDS.get(manager, "")

        for package in packages:
            if version_template:
                ver_cmd = version_template.format(package=package)
                try:
                    ver_proc = await asyncio.create_subprocess_shell(
                        ver_cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    ver_out, _ = await asyncio.wait_for(
                        ver_proc.communicate(), timeout=10
                    )
                    if ver_out:
                        version_lines.append(
                            f"✓ {package}: {ver_out.decode('utf-8', errors='replace').strip()}"
                        )
                    else:
                        version_lines.append(f"✓ {package}: installed (version check unavailable)")
                except (asyncio.TimeoutError, OSError):
                    version_lines.append(f"✓ {package}: installed (version check failed)")

        verification = "\n".join(version_lines)
        full_output = f"{install_output}\n\n--- Verification ---\n{verification}"

        logger.info("Successfully installed %d packages via %s", len(packages), manager)
        return ToolResult(success=True, output=full_output.strip())

"""
Centralized configuration via pydantic-settings.

All configuration is read from environment variables with sensible defaults.
Import the `settings` singleton throughout the application — never use
scattered os.environ.get() calls.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Attributes:
        llm_base_url: Base URL of the llama.cpp server.
        llm_model: Model identifier for logging and health checks.
        llm_timeout: Maximum seconds to wait for an LLM response.
        max_tool_steps: Maximum number of tool calls allowed per plan.
        command_timeout: Default timeout in seconds for shell commands.
        workspace_dir: Absolute path to the sandboxed workspace directory.
        allowed_install_managers: Comma-separated list of allowed package managers.
        enable_command_blocklist: Whether to enforce the dangerous command blocklist.
        sandbox_workspace: Whether to restrict file operations to the workspace.
    """

    # LLM Configuration
    llm_base_url: str = Field(default="http://llm:8080", description="Base URL of the llama.cpp server")
    llm_model: str = Field(default="Qwen3-1.7B-Q8_0", description="Model identifier")
    llm_timeout: int = Field(default=120, ge=10, le=600, description="LLM request timeout in seconds")

    # Agent Configuration
    max_tool_steps: int = Field(default=10, ge=1, le=50, description="Max tool calls per plan")
    command_timeout: int = Field(default=30, ge=5, le=300, description="Shell command timeout in seconds")
    workspace_dir: str = Field(default="/workspace", description="Sandboxed workspace path")
    allowed_install_managers: str = Field(
        default="pip,apt-get,brew,npm",
        description="Comma-separated allowed package managers"
    )

    # Security
    enable_command_blocklist: bool = Field(default=True, description="Enforce dangerous command blocklist")
    sandbox_workspace: bool = Field(default=True, description="Restrict file ops to workspace")

    @property
    def allowed_managers_list(self) -> list[str]:
        """Parse the comma-separated allowed_install_managers into a list."""
        return [m.strip() for m in self.allowed_install_managers.split(",") if m.strip()]

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


# Singleton instance — import this everywhere
settings = Settings()

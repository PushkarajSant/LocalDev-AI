"""
LocalDev AI Agent — FastAPI Application

Main entry point for the agent service. Provides endpoints for:
- POST /api/task — Submit a task (returns SSE stream)
- GET  /api/health — Health check with LLM status
- GET  /api/tools — List available tools
- GET  /api/workspace — List workspace contents
- DELETE /api/workspace/{path} — Delete workspace item
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from config import settings
from core.agent import init_playbooks, run_task
from models.message import AgentStatus, HealthResponse, ToolInfo
from models.task import TaskRequest
from tools.registry import ToolRegistry, register_all_tools

# ─────────────────────────────────────────────
# Logging Configuration
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Global State
# ─────────────────────────────────────────────
registry = ToolRegistry()
system_context: dict | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    global system_context

    logger.info("Starting LocalDev AI Agent...")

    # Register all tools
    register_all_tools(registry)
    logger.info("Registered %d tools", len(registry))

    # Load playbooks
    playbook_count = init_playbooks()
    logger.info("Loaded %d playbooks", playbook_count)

    # Collect system info for LLM context
    sys_info_tool = registry.get("system_info")
    if sys_info_tool:
        result = await sys_info_tool.execute()
        if result.success:
            system_context = {"system_info": result.output}
            logger.info("System context collected")

    # Ensure workspace exists
    workspace = Path(settings.workspace_dir)
    workspace.mkdir(parents=True, exist_ok=True)
    logger.info("Workspace ready: %s", workspace)

    yield

    logger.info("Shutting down LocalDev AI Agent")


# ─────────────────────────────────────────────
# FastAPI Application
# ─────────────────────────────────────────────
app = FastAPI(
    title="LocalDev AI Agent",
    description="A fully local AI assistant for developer and DevOps tasks.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow the UI (localhost:3000) and development origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",  # Vite dev server
        "http://ui:80",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# Request Logging Middleware
# ─────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every request with timestamp, method, path, duration, and status."""
    start = time.monotonic()
    response = await call_next(request)
    duration_ms = int((time.monotonic() - start) * 1000)
    logger.info(
        "%s %s → %d (%dms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@app.post("/api/task")
async def submit_task(request: TaskRequest):
    """Submit a natural language task for the agent to execute.

    Returns a Server-Sent Events stream with real-time progress updates.
    Each event is a JSON object with a 'type' key.

    Event types: status, plan, step_start, step_result, thinking, complete, error
    """
    logger.info("Task submitted: %s", request.task[:100])

    async def event_generator():
        async for event in run_task(
            task=request.task,
            registry=registry,
            system_context=system_context,
        ):
            yield event

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable Nginx buffering
        },
    )


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Check agent health and LLM connectivity.

    Returns the agent status, LLM connection state, loaded model name,
    number of registered tools, and workspace path.
    """
    llm_connected = False
    status = AgentStatus.INITIALIZING

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.llm_base_url}/health")
            if response.status_code == 200:
                llm_connected = True
                status = AgentStatus.READY
    except httpx.RequestError:
        status = AgentStatus.LLM_UNAVAILABLE

    return HealthResponse(
        status=status,
        llm_connected=llm_connected,
        llm_model=settings.llm_model,
        tools_registered=len(registry),
        workspace=settings.workspace_dir,
    )


@app.get("/api/tools")
async def list_tools() -> list[ToolInfo]:
    """List all available tools with their names, descriptions, and schemas."""
    return [
        ToolInfo(
            name=schema["name"],
            description=schema["description"],
            schema=schema["parameters"],
        )
        for schema in registry.get_all_schemas()
    ]


@app.get("/api/workspace")
async def list_workspace():
    """List the workspace directory contents (up to 3 levels deep).

    Returns a formatted directory tree string.
    """
    from tools.file_ops import _format_tree

    workspace = Path(settings.workspace_dir)
    if not workspace.is_dir():
        return {"tree": "Workspace directory not found", "path": str(workspace)}

    tree = f"{workspace.name}/\n{_format_tree(workspace)}"
    return {"tree": tree, "path": str(workspace)}


@app.delete("/api/workspace/{path:path}")
async def delete_workspace_item(path: str):
    """Delete a file or empty directory from the workspace.

    Safety: Only deletes within WORKSPACE_DIR. Cannot delete non-empty directories.
    """
    workspace = Path(settings.workspace_dir).resolve()
    target = (workspace / path).resolve()

    # Security check
    try:
        target.relative_to(workspace)
    except ValueError:
        raise HTTPException(status_code=403, detail="Path is outside workspace")

    if not target.exists():
        raise HTTPException(status_code=404, detail="Path not found")

    if target.is_file():
        target.unlink()
        return {"deleted": str(target), "type": "file"}
    elif target.is_dir():
        try:
            target.rmdir()  # Only removes empty directories
            return {"deleted": str(target), "type": "directory"}
        except OSError:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete non-empty directory. Remove contents first.",
            )
    else:
        raise HTTPException(status_code=400, detail="Unknown path type")

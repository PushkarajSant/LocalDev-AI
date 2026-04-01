# 🤖 LocalDev AI

**A fully local, containerized AI assistant that automates developer and DevOps tasks using natural language.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-green.svg)](https://python.org)
[![Docker Required](https://img.shields.io/badge/Docker-Required-blue.svg)](https://docker.com)
[![GitHub Issues](https://img.shields.io/github/issues/yourusername/localdev-ai)](https://github.com/yourusername/localdev-ai/issues)
[![GitHub Stars](https://img.shields.io/github/stars/yourusername/localdev-ai)](https://github.com/yourusername/localdev-ai/stargazers)

> Zero cloud dependency. Zero telemetry. Runs entirely on your machine with under 4 GB RAM.

## Table of Contents

- [What It Does](#what-it-does)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [System Requirements](#system-requirements)
- [Tool Reference](#tool-reference)
- [Configuration](#configuration)
- [API Documentation](#api-documentation)
- [Development Guide](#development-guide)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## What It Does

Type a natural language instruction, and LocalDev AI plans and executes it step-by-step:

**Example 1 — Scaffold a project:**
```
You: "Create a Python FastAPI project called my-api"
Agent: ✓ Scaffolded python-fastapi project with 7 files (main.py, Dockerfile, tests, etc.)
```

**Example 2 — Install packages and create files:**
```
You: "Install flask and create a basic web app"
Agent: ✓ Installed flask via pip ✓ Created app.py with routes ✓ Generated README
```

**Example 3 — System operations:**
```
You: "Set up a Terraform project for AWS with S3 and EC2"
Agent: ✓ Created main.tf, variables.tf, outputs.tf, terraform.tfvars, README.md
```

---

## Architecture

```
┌──────────────┐    ┌───────────────┐    ┌──────────────────┐
│              │    │               │    │                  │
│   React UI   │───▶│  Python Agent │───▶│  Qwen3-0.6B LLM  │
│  (port 3000) │    │  (port 8000)  │    │  (llama.cpp)      │
│              │◀───│               │◀───│  (port 8080)      │
└──────────────┘    └───────┬───────┘    └──────────────────┘
                            │
                    ┌───────▼───────┐
                    │   Tool Layer  │
                    ├───────────────┤
                    │ • run_command │
                    │ • file_ops    │
                    │ • pkg_install │
                    │ • scaffold    │
                    │ • doc_gen     │
                    │ • system_info │
                    └───────────────┘
```

**Flow:** User → React UI → FastAPI Agent → LLM (generates plan) → Tools (execute plan) → Results streamed back via SSE

---

## Quick Start

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) (with Docker Compose v2)
- ~1.5 GB free disk space (for the model and containers)
- 4 GB RAM available for the system

### 3-Step Setup

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/localdev-ai.git
cd localdev-ai

# 2. Download the LLM model (~1.1 GB)
bash llm/download_model.sh

# 3. Start all services
docker compose up
```

Open **http://localhost:3000** and start typing tasks!

---

## System Requirements

| Requirement | Minimum |
|-------------|---------|
| **OS** | Linux, macOS, or Windows (via Docker Desktop) |
| **RAM** | 4 GB available (3 GB for LLM, 512 MB for agent, 256 MB for UI) |
| **Disk** | ~1.5 GB (700 MB model + containers) |
| **Docker** | Docker Engine 24+ with Compose v2 |
| **CPU** | Any x86_64 (no GPU required) |

---

## Tool Reference

| Tool | Purpose | Example Usage |
|------|---------|---------------|
| `run_command` | Execute shell commands with safety blocklist | Run tests, check versions |
| `file_ops` | Create, read, write, delete files and directories | Create config files, read logs |
| `package_installer` | Install packages via pip, apt, brew, npm | Install Python/Node dependencies |
| `project_scaffold` | Generate complete project structures | FastAPI, Express, Terraform templates |
| `doc_generator` | Generate README and documentation | Auto-document any project directory |
| `system_info` | Report OS, RAM, CPU, installed runtimes | System audit before setup tasks |

---

## Configuration

All configuration is via environment variables. See `.env.example` for defaults.

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_BASE_URL` | `http://llm:8080` | llama.cpp server URL |
| `LLM_MODEL` | `Qwen3-1.7B-Q8_0` | Model identifier |
| `LLM_TIMEOUT` | `120` | LLM request timeout (seconds) |
| `MAX_TOOL_STEPS` | `10` | Max tool calls per task |
| `COMMAND_TIMEOUT` | `30` | Shell command timeout (seconds) |
| `WORKSPACE_DIR` | `/workspace` | Sandboxed workspace path |
| `ALLOWED_INSTALL_MANAGERS` | `pip,apt-get,brew,npm` | Permitted package managers |
| `ENABLE_COMMAND_BLOCKLIST` | `true` | Block dangerous shell commands |
| `SANDBOX_WORKSPACE` | `true` | Restrict file ops to workspace |

---

## API Documentation

The agent provides a REST API for task execution and management.

### Endpoints

- `POST /api/task` - Submit a task (returns SSE stream)
- `GET /api/health` - Health check with LLM status
- `GET /api/tools` - List available tools
- `GET /api/workspace` - List workspace contents
- `DELETE /api/workspace/{path}` - Delete workspace item

### Task Submission

Submit a natural language task:

```bash
curl -X POST http://localhost:8000/api/task \
  -H "Content-Type: application/json" \
  -d '{"task": "Create a Python Flask app"}'
```

Returns a Server-Sent Events stream with progress updates.

---

## Development Guide

### Adding a New Tool

1. Create `agent/tools/my_tool.py`:

```python
from tools.base import BaseTool, ToolResult

class MyTool(BaseTool):
    name = "my_tool"
    description = "What this tool does"
    retryable = False

    def get_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "arg1": {"type": "string", "description": "First argument"},
            },
            "required": ["arg1"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        arg1 = kwargs.get("arg1", "")
        # Your logic here
        return ToolResult(success=True, output="Done!")
```

2. Register it in `agent/tools/registry.py`:
```python
from tools.my_tool import MyTool
tools = [
    # ... existing tools
    MyTool(),
]
```

3. Add tests in `agent/tests/test_tools.py`

### Running Tests

```bash
cd agent
pip install -r requirements.txt
python -m pytest tests/ -v
```

### Development Mode (without Docker)

```bash
# Terminal 1: Agent
cd agent && uvicorn main:app --reload --port 8000

# Terminal 2: UI
cd ui && npm install && npm run dev
```

---

## Troubleshooting

### Common Issues

**LLM not responding**
- Ensure the model is downloaded: `bash llm/download_model.sh`
- Check LLM health: `curl http://localhost:8080/health`
- Verify Docker containers are running: `docker ps`

**Out of memory**
- Increase Docker memory limit to 4GB+
- Use a smaller model if available
- Close other memory-intensive applications

**Port conflicts**
- Ensure ports 3000, 8000, 8080 are free
- Modify docker-compose.yml ports if needed

**Permission errors**
- On Linux/Mac, ensure Docker has access to the workspace directory
- On Windows, use WSL2 for better compatibility

### Getting Help

- [GitHub Issues](https://github.com/yourusername/localdev-ai/issues)
- Check agent logs: `docker logs localdev-ai-agent-1`

---

## Roadmap

| Version | Focus | Features |
|---------|-------|----------|
| **v0.1** | Core | Tool execution, project scaffolding, streaming UI |
| **v0.2** | Kubernetes | kubectl helper, manifest generation, cluster diagnostics |
| **v0.3** | DevSecOps | Security scanning, dependency auditing, compliance checks |
| **v0.4** | Multi-model | Swap LLM models, support Phi-3, Llama 3, Mistral |
| **v0.5** | Plugins | User-defined tools, tool marketplace, custom templates |

---

## Contributing

We follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add kubernetes tool
fix: resolve timeout in package installer
docs: update tool reference table
```

### PR Process

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Write tests for your changes
4. Ensure all tests pass: `python -m pytest tests/ -v`
5. Submit a pull request

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built with ❤️ for developers who value privacy and local-first tools.
</p>

<p align="center">
  <a href="https://github.com/yourusername/localdev-ai">GitHub</a> •
  <a href="https://github.com/yourusername/localdev-ai/issues">Issues</a> •
  <a href="https://github.com/yourusername/localdev-ai/discussions">Discussions</a> •
  <a href="https://github.com/yourusername/localdev-ai/blob/main/CONTRIBUTING.md">Contributing</a>
</p>

"""
ProjectScaffoldTool — Generate complete project directory structures.

Supports templates: python-fastapi, python-cli, node-express,
terraform-aws, and generic. Each template creates real, working
starter files — not placeholder comments.
"""

from __future__ import annotations

import logging
from pathlib import Path

from config import settings
from tools.base import BaseTool, ToolResult
from tools.file_ops import _resolve_safe_path

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Template Definitions — real, working content
# ─────────────────────────────────────────────

def _python_fastapi_files(name: str) -> dict[str, str]:
    """Generate files for a Python FastAPI project."""
    return {
        "main.py": f'''"""
{name} — FastAPI Application
"""

from fastapi import FastAPI

app = FastAPI(
    title="{name}",
    description="A FastAPI application scaffolded by LocalDev AI.",
    version="0.1.0",
)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {{"message": "Welcome to {name}", "status": "running"}}


@app.get("/api/hello/{{name}}")
async def hello(name: str):
    """Greet a user by name."""
    return {{"greeting": f"Hello, {{name}}! Welcome to {name}."}}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
''',
        "requirements.txt": "fastapi==0.115.0\nuvicorn[standard]==0.32.0\n",
        "Dockerfile": f"""FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
""",
        ".gitignore": """__pycache__/
*.py[cod]
*$py.class
*.egg-info/
dist/
build/
venv/
.venv/
.env
.pytest_cache/
""",
        "README.md": f"""# {name}

A FastAPI application scaffolded by LocalDev AI.

## Setup

```bash
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\\Scripts\\activate  # Windows
pip install -r requirements.txt
```

## Run

```bash
uvicorn main:app --reload
```

API will be available at `http://localhost:8000`.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Health check |
| GET | `/api/hello/{{name}}` | Greet a user |

## Docker

```bash
docker build -t {name} .
docker run -p 8000:8000 {name}
```
""",
        "tests/__init__.py": "",
        "tests/test_main.py": f'''"""Tests for {name} API."""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_root():
    """Test the root endpoint returns a welcome message."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["status"] == "running"


def test_hello():
    """Test the hello endpoint greets by name."""
    response = client.get("/api/hello/World")
    assert response.status_code == 200
    data = response.json()
    assert "World" in data["greeting"]
''',
    }


def _python_cli_files(name: str) -> dict[str, str]:
    """Generate files for a Python CLI project."""
    return {
        "main.py": f'''"""
{name} — Command Line Application
"""

import argparse
import sys


def greet(name: str, uppercase: bool = False) -> str:
    """Generate a greeting message."""
    message = f"Hello, {{name}}! Welcome to {name}."
    return message.upper() if uppercase else message


def main() -> int:
    """Entry point for the CLI application."""
    parser = argparse.ArgumentParser(
        prog="{name}",
        description="{name} — A CLI tool scaffolded by LocalDev AI",
    )
    parser.add_argument("name", help="Name to greet")
    parser.add_argument(
        "--uppercase", "-u", action="store_true", help="Print in uppercase"
    )

    args = parser.parse_args()
    print(greet(args.name, args.uppercase))
    return 0


if __name__ == "__main__":
    sys.exit(main())
''',
        "requirements.txt": "# No external dependencies for this CLI tool\n",
        ".gitignore": """__pycache__/
*.py[cod]
*$py.class
dist/
build/
*.egg-info/
venv/
.venv/
""",
        "README.md": f"""# {name}

A command-line tool scaffolded by LocalDev AI.

## Usage

```bash
python main.py <name> [--uppercase]
```

### Examples

```bash
python main.py World
# Hello, World! Welcome to {name}.

python main.py World --uppercase
# HELLO, WORLD! WELCOME TO {name.upper()}.
```
""",
        "tests/__init__.py": "",
        "tests/test_main.py": f'''"""Tests for {name} CLI."""

from main import greet


def test_greet():
    """Test basic greeting."""
    result = greet("World")
    assert "World" in result


def test_greet_uppercase():
    """Test uppercase greeting."""
    result = greet("World", uppercase=True)
    assert result == result.upper()
''',
    }


def _node_express_files(name: str) -> dict[str, str]:
    """Generate files for a Node.js Express project."""
    return {
        "package.json": f'''{{
  "name": "{name}",
  "version": "1.0.0",
  "description": "An Express.js application scaffolded by LocalDev AI",
  "main": "index.js",
  "scripts": {{
    "start": "node index.js",
    "dev": "node --watch index.js",
    "test": "node --test tests/test_index.js"
  }},
  "dependencies": {{
    "express": "^4.21.0"
  }},
  "license": "MIT"
}}
''',
        "index.js": f'''/**
 * {name} — Express.js Application
 */

const express = require("express");
const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());

app.get("/", (req, res) => {{
  res.json({{ message: "Welcome to {name}", status: "running" }});
}});

app.get("/api/hello/:name", (req, res) => {{
  res.json({{ greeting: `Hello, ${{req.params.name}}! Welcome to {name}.` }});
}});

app.listen(PORT, () => {{
  console.log(`{name} listening on port ${{PORT}}`);
}});

module.exports = app;
''',
        ".gitignore": """node_modules/
.env
dist/
coverage/
*.log
""",
        "README.md": f"""# {name}

An Express.js application scaffolded by LocalDev AI.

## Setup

```bash
npm install
```

## Run

```bash
npm start
# or for development with auto-reload:
npm run dev
```

API will be available at `http://localhost:3000`.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Health check |
| GET | `/api/hello/:name` | Greet a user |
""",
        "tests/test_index.js": f'''/**
 * Tests for {name}
 */

const {{ describe, it }} = require("node:test");
const assert = require("node:assert");

describe("{name}", () => {{
  it("should export the app", () => {{
    const app = require("../index");
    assert.ok(app);
  }});
}});
''',
    }


def _terraform_aws_files(name: str) -> dict[str, str]:
    """Generate files for a Terraform AWS project."""
    return {
        "main.tf": f'''# {name} — Terraform AWS Infrastructure
# Scaffolded by LocalDev AI

terraform {{
  required_version = ">= 1.0"

  required_providers {{
    aws = {{
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }}
  }}
}}

provider "aws" {{
  region = var.region
}}

# EC2 Instance
resource "aws_instance" "main" {{
  ami           = data.aws_ami.amazon_linux.id
  instance_type = var.instance_type

  tags = {{
    Name    = var.project_name
    Project = var.project_name
  }}
}}

# Latest Amazon Linux 2023 AMI
data "aws_ami" "amazon_linux" {{
  most_recent = true
  owners      = ["amazon"]

  filter {{
    name   = "name"
    values = ["al2023-ami-*-kernel-*-x86_64"]
  }}

  filter {{
    name   = "virtualization-type"
    values = ["hvm"]
  }}
}}

# S3 Bucket
resource "aws_s3_bucket" "main" {{
  bucket = "${{var.project_name}}-bucket"

  tags = {{
    Name    = "${{var.project_name}}-bucket"
    Project = var.project_name
  }}
}}

resource "aws_s3_bucket_versioning" "main" {{
  bucket = aws_s3_bucket.main.id

  versioning_configuration {{
    status = "Enabled"
  }}
}}
''',
        "variables.tf": f'''# Variables for {name}

variable "region" {{
  description = "AWS region to deploy resources"
  type        = string
  default     = "us-east-1"
}}

variable "instance_type" {{
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
}}

variable "project_name" {{
  description = "Project name used for tagging and naming"
  type        = string
  default     = "{name}"
}}
''',
        "outputs.tf": f'''# Outputs for {name}

output "instance_id" {{
  description = "ID of the EC2 instance"
  value       = aws_instance.main.id
}}

output "instance_public_ip" {{
  description = "Public IP of the EC2 instance"
  value       = aws_instance.main.public_ip
}}

output "s3_bucket_name" {{
  description = "Name of the S3 bucket"
  value       = aws_s3_bucket.main.id
}}

output "s3_bucket_arn" {{
  description = "ARN of the S3 bucket"
  value       = aws_s3_bucket.main.arn
}}
''',
        "terraform.tfvars": f'''# Example variable values for {name}
# Copy and modify as needed

region        = "us-east-1"
instance_type = "t3.micro"
project_name  = "{name}"
''',
        ".gitignore": """.terraform/
*.tfstate
*.tfstate.backup
*.tfvars
!terraform.tfvars.example
.terraform.lock.hcl
""",
        "README.md": f"""# {name}

Terraform AWS infrastructure scaffolded by LocalDev AI.

## Resources

- **EC2 Instance**: Amazon Linux 2023 instance
- **S3 Bucket**: Versioned storage bucket

## Setup

1. Install [Terraform](https://www.terraform.io/downloads)
2. Configure AWS credentials:
   ```bash
   aws configure
   ```

## Usage

```bash
# Initialize Terraform
terraform init

# Preview changes
terraform plan

# Apply infrastructure
terraform apply

# Destroy when done
terraform destroy
```

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `region` | `us-east-1` | AWS region |
| `instance_type` | `t3.micro` | EC2 instance type |
| `project_name` | `{name}` | Project name for tags |
""",
    }


def _generic_files(name: str) -> dict[str, str]:
    """Generate files for a generic project."""
    return {
        "README.md": f"""# {name}

A project scaffolded by LocalDev AI.

## Getting Started

Add your project files to this directory.

## Structure

```
{name}/
├── README.md
├── src/
│   └── .gitkeep
├── tests/
│   └── .gitkeep
└── docs/
    └── .gitkeep
```
""",
        ".gitignore": """# OS
.DS_Store
Thumbs.db

# IDE
.vscode/
.idea/
*.swp
""",
        "src/.gitkeep": "",
        "tests/.gitkeep": "",
        "docs/.gitkeep": "",
    }


# Template dispatch table
TEMPLATES: dict[str, callable] = {
    "python-fastapi": _python_fastapi_files,
    "python-cli": _python_cli_files,
    "node-express": _node_express_files,
    "terraform-aws": _terraform_aws_files,
    "generic": _generic_files,
}


class ProjectScaffoldTool(BaseTool):
    """Generate complete project structures from templates.

    Each template creates real, working starter files with proper
    content — not placeholder comments. All files are created within
    the sandboxed workspace directory.
    """

    name = "project_scaffold"
    description = (
        "Generate a complete project structure from a template. "
        "Supported templates: python-fastapi, python-cli, node-express, "
        "terraform-aws, generic."
    )
    retryable = False

    def get_schema(self) -> dict:
        """Return JSON Schema for project_scaffold arguments."""
        return {
            "type": "object",
            "properties": {
                "template": {
                    "type": "string",
                    "enum": list(TEMPLATES.keys()),
                    "description": "Project template to use",
                },
                "project_name": {
                    "type": "string",
                    "description": "Name of the project",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination path relative to the workspace",
                },
            },
            "required": ["template", "project_name"],
        }

    async def execute(self, **kwargs) -> ToolResult:
        """Scaffold a project from a template.

        Args:
            template: Template identifier.
            project_name: Name for the new project.
            destination: Optional destination path (defaults to project_name).

        Returns:
            ToolResult listing all created files.
        """
        template_name: str = kwargs.get("template", "")
        project_name: str = kwargs.get("project_name", "")
        destination: str = kwargs.get("destination", project_name)

        if not template_name or not project_name:
            return ToolResult(
                success=False, output="",
                error="Both 'template' and 'project_name' are required",
            )

        template_fn = TEMPLATES.get(template_name)
        if template_fn is None:
            return ToolResult(
                success=False, output="",
                error=f"Unknown template '{template_name}'. Available: {list(TEMPLATES.keys())}",
            )

        # Resolve the destination within the workspace
        base_path = _resolve_safe_path(destination)
        files = template_fn(project_name)
        created: list[str] = []

        for rel_path, content in files.items():
            file_path = base_path / rel_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            created.append(str(file_path.relative_to(base_path)))

        logger.info(
            "Scaffolded '%s' project '%s' with %d files at %s",
            template_name, project_name, len(created), base_path,
        )

        file_list = "\n".join(f"  ✓ {f}" for f in sorted(created))
        return ToolResult(
            success=True,
            output=(
                f"Scaffolded {template_name} project '{project_name}' at {base_path}\n"
                f"\nCreated {len(created)} files:\n{file_list}"
            ),
        )

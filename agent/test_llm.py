import httpx
import json

from tools.registry import ToolRegistry
from core.planner import SYSTEM_PROMPT_TEMPLATE

registry = ToolRegistry()
tool_schemas = registry.get_schema_as_prompt_string()

system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
    tool_schemas=tool_schemas,
    max_steps=10,
)

task = "delete AutoCAD 2013 64-BIT folder"
user_message = f"<think_mode>enabled</think_mode>\n\nTask: {task}"

payload = {
    "model": "Qwen3-0.6B-Q8_0",
    "messages": [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ],
    "temperature": 0.1
}

try:
    with httpx.Client() as client:
        resp = client.post("http://llm:8080/v1/chat/completions", json=payload, timeout=60)
        print("Status:", resp.status_code)
        data = resp.json()
        print("Content:", data["choices"][0]["message"]["content"])
except Exception as e:
    print("Error:", e)

import asyncio
from core.agent import run_task, init_playbooks
from tools.registry import ToolRegistry

async def main():
    init_playbooks()
    registry = ToolRegistry()
    registry.discover_tools("tools")
    generator = run_task("create a file named hello.txt", registry, system_context={})
    async for event in generator:
        print(event)

if __name__ == "__main__":
    asyncio.run(main())    

"""stdio MCP session shared by the LangGraph clients."""

from __future__ import annotations

import asyncio
import os
import sys
import threading
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tools import StructuredTool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel, Field, create_model

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "mcp_server.py"


class PrintTools(BaseCallbackHandler):
    """Print each tool call the graph actually executes."""

    def on_tool_start(self, serialized, input_str, **kwargs) -> None:
        name = serialized.get("name", "?")
        print(f"tool={name} args={input_str}", flush=True)


def _schema_model(tool_name: str, schema: dict) -> type[BaseModel]:
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    type_map = {"string": str, "integer": int, "number": float, "boolean": bool}
    fields = {}
    for key, spec in props.items():
        py_type = type_map.get(spec.get("type"), str)
        description = spec.get("description", "")
        if key in required:
            fields[key] = (py_type, Field(..., description=description))
        else:
            fields[key] = (py_type | None, Field(default=None, description=description))
    if not fields:
        fields["unused"] = (str | None, Field(default=None))
    return create_model(f"{tool_name}_args", **fields)


def _blocks(result) -> str:
    parts: list[str] = []
    for block in result.content:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


class MCPRuntime:
    def __init__(self, die_after: str | None = None) -> None:
        env = {}
        if die_after:
            env["MCP_DIE_AFTER"] = die_after
        self.params = StdioServerParameters(
            command=sys.executable,
            args=[str(SERVER)],
            cwd=str(ROOT),
            env=env or None,
        )
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.session: ClientSession | None = None
        self._started = threading.Event()
        self._stop = threading.Event()
        self._closed = threading.Event()
        self._open_error: BaseException | None = None

    def __enter__(self) -> "MCPRuntime":
        self.thread.start()
        asyncio.run_coroutine_threadsafe(self._serve(), self.loop)
        if not self._started.wait(timeout=30):
            raise RuntimeError("MCP server did not start")
        if self._open_error is not None:
            raise self._open_error
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stop.set()
        self._closed.wait(timeout=5)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=2)

    def _run(self, coro):
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result(timeout=20)

    async def _serve(self) -> None:
        try:
            async with stdio_client(self.params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self.session = session
                    self._started.set()
                    while not self._stop.is_set():
                        await asyncio.sleep(0.05)
        except Exception as exc:
            self._open_error = exc
            self._started.set()
        finally:
            self.session = None
            self._closed.set()

    def call(self, name: str, arguments: dict) -> str:
        async def _call():
            assert self.session is not None
            return await self.session.call_tool(name, arguments)

        result = self._run(_call())
        return _blocks(result)

    def tools(self, names: set[str]) -> list[StructuredTool]:
        listed = self._run(self.session.list_tools())
        wrapped: list[StructuredTool] = []
        for tool in listed.tools:
            if tool.name not in names:
                continue
            tool_name = tool.name
            description = tool.description or tool_name

            def _invoke(tool_name: str = tool_name, **kwargs) -> str:
                clean = {key: value for key, value in kwargs.items() if value is not None}
                return self.call(tool_name, clean)

            wrapped.append(
                StructuredTool.from_function(
                    func=_invoke,
                    name=tool_name,
                    description=description,
                    args_schema=_schema_model(tool_name, tool.inputSchema),
                )
            )
        missing = names - {tool.name for tool in wrapped}
        if missing:
            raise RuntimeError(f"MCP server did not expose {sorted(missing)}")
        return wrapped


def inherited_env() -> dict[str, str]:
    """Present so a caller can see we do not forward secrets on purpose."""
    return {key: value for key, value in os.environ.items() if key in {"PATH", "HOME"}}

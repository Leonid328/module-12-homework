"""stdio MCP client with retry, fallback, and a 60 second idempotency cache.

Retry budget: 3 attempts. The backoff schedule is 1s, 2s, 4s.
The third delay is what attempt 3 would wait before a further try; this client
stops at 3 attempts, so a failing call sleeps 1s and then 2s.
Only connection errors, broken pipes, and timeouts are retried.
Validation errors fail on the first attempt and do not fall back.
"""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import datetime

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential

RETRYABLE = (ConnectionError, TimeoutError, BrokenPipeError)
MAX_ATTEMPTS = 3
CACHE_TTL_SECONDS = 60


class MCPValidationError(Exception):
    """Bad arguments or a schema rejection. Never retried."""


class MCPToolError(Exception):
    """The tool ran and returned an application error. Not a transport failure."""


class ResilientMCPClient:
    def __init__(
        self,
        command: str = sys.executable,
        args: list[str] | None = None,
        cwd: str | None = None,
        fallbacks: dict[str, str] | None = None,
        transport=None,
        clock=time.monotonic,
    ) -> None:
        self.params = StdioServerParameters(command=command, args=args or [], cwd=cwd)
        self.fallbacks = dict(fallbacks or {})
        self.transport = transport
        self.clock = clock
        self.session: ClientSession | None = None
        self._stack = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread = None
        self._cache: dict[str, tuple[float, object]] = {}

    def connect(self) -> None:
        """Open a stdio session. Tests inject `transport` and skip this."""
        if self.transport is not None:
            return
        self._loop = asyncio.new_event_loop()
        import threading

        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        asyncio.run_coroutine_threadsafe(self._aconnect(), self._loop).result(timeout=30)

    async def _aconnect(self) -> None:
        self._stdio = stdio_client(self.params)
        read, write = await self._stdio.__aenter__()
        self._session_cm = ClientSession(read, write)
        self.session = await self._session_cm.__aenter__()
        await self.session.initialize()

    def close(self) -> None:
        if self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(self._aclose(), self._loop).result(timeout=10)
        self._loop.call_soon_threadsafe(self._loop.stop)

    async def _aclose(self) -> None:
        if getattr(self, "_session_cm", None) is not None:
            await self._session_cm.__aexit__(None, None, None)
        if getattr(self, "_stdio", None) is not None:
            await self._stdio.__aexit__(None, None, None)

    def call_tool(self, name: str, arguments: dict, idempotency_key: str | None = None):
        if idempotency_key:
            cached = self._cache.get(idempotency_key)
            if cached and cached[0] > self.clock():
                self._log(f"tool={name} status=cache_hit key={idempotency_key}")
                return cached[1]
        try:
            result = self._with_retry(name, arguments)
        except MCPValidationError:
            self._log(f"tool={name} status=validation_rejected")
            raise
        except RETRYABLE as exc:
            secondary = self.fallbacks.get(name)
            self._log(f"tool={name} status=exhausted error={type(exc).__name__}: {exc}")
            if not secondary:
                raise
            self._log(f"status=fallback from={name} to={secondary}")
            result = self._with_retry(secondary, arguments)
        if idempotency_key:
            self._cache[idempotency_key] = (self.clock() + CACHE_TTL_SECONDS, result)
        return result

    def _with_retry(self, name: str, arguments: dict):
        retrying = Retrying(
            stop=stop_after_attempt(MAX_ATTEMPTS),
            wait=wait_exponential(multiplier=1, min=1, max=4),
            retry=retry_if_exception_type(RETRYABLE),
            reraise=True,
        )
        for attempt in retrying:
            with attempt:
                number = attempt.retry_state.attempt_number
                self._log(f"attempt={number} tool={name} status=start")
                try:
                    return self._invoke(name, arguments)
                except Exception as exc:
                    self._log(
                        f"attempt={number} tool={name} status=failure error={type(exc).__name__}: {exc}"
                    )
                    raise
        raise RuntimeError("retry loop ended without a result")

    def _invoke(self, name: str, arguments: dict):
        if self.transport is not None:
            return self.transport(name, arguments)
        if self.session is None or self._loop is None:
            raise ConnectionError("MCP server is not connected")
        future = asyncio.run_coroutine_threadsafe(self._acall(name, arguments), self._loop)
        try:
            return future.result(timeout=30)
        except TimeoutError as exc:
            raise TimeoutError(str(exc)) from exc

    async def _acall(self, name: str, arguments: dict):
        assert self.session is not None
        result = await self.session.call_tool(name, arguments)
        text = "\n".join(getattr(block, "text", "") for block in result.content)
        if result.isError:
            lowered = text.lower()
            if "valid" in lowered or "missing" in lowered or "schema" in lowered:
                raise MCPValidationError(text or "validation error")
            raise MCPToolError(text or "tool error")
        return text

    def _log(self, message: str) -> None:
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        print(f"{stamp} {message}", file=sys.stderr)

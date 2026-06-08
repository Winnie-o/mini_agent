"""Agent hook that adapts runner events into channel progress UI."""

from __future__ import annotations

import json
import logging
from typing import Any, Awaitable, Callable

from resume_agent.agent.hook import AgentHook, AgentHookContext

logger = logging.getLogger(__name__)


def format_tool_hints(tool_calls: list[Any], max_length: int = 40) -> str:
    """Format tool call information into readable hints."""
    hints: list[str] = []
    for tc in tool_calls:
        name = tc.name if hasattr(tc, "name") else str(tc)
        if len(name) > max_length:
            name = name[:max_length - 3] + "..."
        args = tc.arguments if hasattr(tc, "arguments") else {}
        if isinstance(args, dict):
            args_str = ", ".join(f"{k}={v}" for k, v in list(args.items())[:2])
            if len(args) > 2:
                args_str += ", ..."
        else:
            args_str = str(args)[:100]
        hints.append(f"{name}({args_str})")
    return "\n".join(hints)


class AgentProgressHook(AgentHook):
    """Translate runner lifecycle events into user-visible progress signals."""

    def __init__(
        self,
        on_progress: Callable[..., Awaitable[None]] | None = None,
        on_stream: Callable[[str], Awaitable[None]] | None = None,
        on_stream_end: Callable[..., Awaitable[None]] | None = None,
        *,
        channel: str = "cli",
        chat_id: str = "direct",
        tool_hint_max_length: int = 40,
        on_iteration: Callable[[int], None] | None = None,
    ) -> None:
        super().__init__(reraise=True)
        self._on_progress = on_progress
        self._on_stream = on_stream
        self._on_stream_end = on_stream_end
        self._channel = channel
        self._chat_id = chat_id
        self._tool_hint_max_length = tool_hint_max_length
        self._on_iteration = on_iteration

    def wants_streaming(self) -> bool:
        return self._on_stream is not None

    async def on_stream(self, context: AgentHookContext, delta: str) -> None:
        if delta and self._on_stream:
            await self._on_stream(delta)

    async def on_stream_end(self, context: AgentHookContext, *, resuming: bool) -> None:
        if self._on_stream_end:
            await self._on_stream_end(resuming=resuming)

    async def before_iteration(self, context: AgentHookContext) -> None:
        if self._on_iteration:
            self._on_iteration(context.iteration)
        logger.debug(
            "Starting agent loop iteration %s for session %s:%s",
            context.iteration,
            self._channel,
            self._chat_id,
        )

    async def before_execute_tools(self, context: AgentHookContext) -> None:
        if self._on_progress and context.tool_calls:
            tool_hint = format_tool_hints(context.tool_calls, max_length=self._tool_hint_max_length)
            await self._on_progress(tool_hint, tool_hint=True)

        for tc in context.tool_calls:
            args_str = json.dumps(tc.args if hasattr(tc, "args") else {}, ensure_ascii=False)
            logger.info("Tool call: %s(%s)", tc.name, args_str[:200])

    async def emit_reasoning(self, reasoning_content: str | None) -> None:
        if self._on_progress and reasoning_content:
            await self._on_progress(reasoning_content, reasoning=True)

    async def emit_reasoning_end(self) -> None:
        pass

    async def after_iteration(self, context: AgentHookContext) -> None:
        u = context.usage or {}
        logger.debug(
            "LLM usage: prompt=%s completion=%s",
            u.get("prompt_tokens", 0),
            u.get("completion_tokens", 0),
        )

    def finalize_content(self, context: AgentHookContext, content: str | None) -> str | None:
        return content
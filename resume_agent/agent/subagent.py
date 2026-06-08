"""Subagent manager for background task execution."""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from resume_agent.agent.hook import AgentHook, AgentHookContext
from resume_agent.agent.runner import AgentRunner, AgentRunSpec
from resume_agent.llm.base import BaseLLM

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SubagentStatus:
    """Real-time status of a running subagent."""

    task_id: str
    label: str
    task_description: str
    started_at: float          # time.monotonic()
    phase: str = "initializing"  # initializing | awaiting_tools | tools_completed | final_response | done | error
    iteration: int = 0
    tool_events: list = field(default_factory=list)   # [{name, status, detail}, ...]
    usage: dict = field(default_factory=dict)          # token usage
    stop_reason: str | None = None
    error: str | None = None


class _SubagentHook(AgentHook):
    """Hook for subagent execution — logs tool calls and updates status."""

    def __init__(self, task_id: str, status: SubagentStatus | None = None) -> None:
        super().__init__()
        self._task_id = task_id
        self._status = status

    async def before_execute_tools(self, context: AgentHookContext) -> None:
        for tc in context.tool_calls:
            args_str = json.dumps(tc.args if hasattr(tc, "args") else {}, ensure_ascii=False)
            logger.debug(
                "Subagent [%s] executing: %s with arguments: %s",
                self._task_id, tc.name, args_str,
            )

    async def after_iteration(self, context: AgentHookContext) -> None:
        if self._status is None:
            return
        self._status.iteration = context.iteration
        self._status.tool_events = list(context.tool_events)
        self._status.usage = dict(context.usage)
        if context.error:
            self._status.error = str(context.error)


class SubagentManager:
    """Manages background subagent execution."""

    def __init__(
        self,
        llm: BaseLLM,
        tools: dict[str, Callable[..., Any]],
        tool_definitions: list[dict[str, Any]],
        max_tool_result_chars: int = 2000,
        max_iterations: int = 20,
        max_concurrent_subagents: int = 5,
        on_result: Callable[[str, str, str], Awaitable[None]] | None = None,
    ):
        """
        Initialize SubagentManager.

        Args:
            llm: BaseLLM instance for subagent model calls
            tools: Dict of available tools {name: callable}
            tool_definitions: Tool definitions for LLM function calling
            max_tool_result_chars: Max chars for tool results
            max_iterations: Max iterations per subagent
            max_concurrent_subagents: Max concurrent subagents
            on_result: Callback when subagent completes (task_id, status, result)
        """
        self.runner = AgentRunner(llm)
        self._tools = tools
        self._tool_definitions = tool_definitions
        self._max_tool_result_chars = max_tool_result_chars
        self._max_iterations = max_iterations
        self._max_concurrent_subagents = max_concurrent_subagents
        self._on_result = on_result
        self._running_tasks: dict[str, asyncio.Task[None]] = {}
        self._task_statuses: dict[str, SubagentStatus] = {}

    def set_llm(self, llm: BaseLLM) -> None:
        """Update the LLM provider for all subagents."""
        self.runner.set_llm(llm)

    async def spawn(
        self,
        task: str,
        label: str | None = None,
        temperature: float | None = None,
    ) -> str:
        """Spawn a subagent to execute a task in the background."""
        task_id = str(uuid.uuid4())[:8]
        display_label = label or task[:30] + ("..." if len(task) > 30 else "")

        status = SubagentStatus(
            task_id=task_id,
            label=display_label,
            task_description=task,
            started_at=time.monotonic(),
        )
        self._task_statuses[task_id] = status

        bg_task = asyncio.create_task(
            self._run_subagent(task_id, task, display_label, status, temperature)
        )
        self._running_tasks[task_id] = bg_task

        def _cleanup(_: asyncio.Task) -> None:
            self._running_tasks.pop(task_id, None)
            self._task_statuses.pop(task_id, None)

        bg_task.add_done_callback(_cleanup)

        logger.info("Spawned subagent [%s]: %s", task_id, display_label)
        return f"Subagent [{display_label}] started (id: {task_id}). I'll notify you when it completes."

    async def _run_subagent(
        self,
        task_id: str,
        task: str,
        label: str,
        status: SubagentStatus,
        temperature: float | None = None,
    ) -> None:
        """Execute the subagent task."""
        logger.info("Subagent [%s] starting task: %s", task_id, label)

        try:
            system_prompt = self._build_subagent_prompt()
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": task},
            ]

            result = await self.runner.run(AgentRunSpec(
                initial_messages=messages,
                tools=self._tools,
                tool_definitions=self._tool_definitions,
                model="subagent",
                llm=self.runner.llm,
                max_iterations=self._max_iterations,
                max_tool_result_chars=self._max_tool_result_chars,
                hook=_SubagentHook(task_id, status),
                max_iterations_message="Task completed but no final response was generated.",
                fail_on_tool_error=True,
                temperature=temperature,
            ))
            status.phase = "done"
            status.stop_reason = result.stop_reason

            if result.stop_reason == "tool_error":
                final_result = result.final_content or "Task failed due to tool error."
                status.phase = "error"
            elif result.stop_reason == "error":
                final_result = result.error or "Error: subagent execution failed."
                status.phase = "error"
            else:
                final_result = result.final_content or "Task completed but no final response was generated."
                logger.info("Subagent [%s] completed successfully", task_id)

            if self._on_result:
                await self._on_result(task_id, status.phase, final_result)

        except Exception as e:
            status.phase = "error"
            status.error = str(e)
            logger.exception("Subagent [%s] failed", task_id)
            if self._on_result:
                await self._on_result(task_id, "error", f"Error: {e}")

    def _build_subagent_prompt(self) -> str:
        """Build a focused system prompt for the subagent."""
        return (
            "You are a helpful subagent assistant. "
            "Your task is to complete the assigned task using the available tools. "
            "Be concise and focused. "
            "Use tools when needed, and provide a clear summary of what was done."
        )

    async def cancel(self, task_id: str) -> bool:
        """Cancel a running subagent by task_id."""
        task = self._running_tasks.get(task_id)
        if task is None or task.done():
            return False
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        return True

    async def cancel_all(self) -> int:
        """Cancel all running subagents. Returns count cancelled."""
        count = 0
        for task in list(self._running_tasks.values()):
            if not task.done():
                task.cancel()
                count += 1
        if count:
            await asyncio.gather(*self._running_tasks.values(), return_exceptions=True)
        return count

    def get_running_count(self) -> int:
        """Return the number of currently running subagents."""
        return len(self._running_tasks)

    def get_status(self, task_id: str) -> SubagentStatus | None:
        """Get status of a subagent by task_id."""
        return self._task_statuses.get(task_id)

    def list_statuses(self) -> list[SubagentStatus]:
        """List status of all subagents (running and completed)."""
        return list(self._task_statuses.values())
"""
Agent执行引擎（Shared execution loop for tool-using agents）

工作流程（Tool-Using Loop）：
  1. 调用LLM模型
  2. 解析LLM的响应（可能是文本或工具调用请求）
  3. 如果有工具调用，执行工具
  4. 将工具结果反馈给LLM
  5. 重复2-5步，直到LLM给出最终答案

这个循环是AI Agent的核心机制。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable

from resume_agent.agent.hook import AgentHook, AgentHookContext, LLMResponse
from resume_agent.llm.base import BaseLLM, ToolCall

logger = logging.getLogger(__name__)

# Constants
_MAX_EMPTY_RETRIES = 2
_MAX_LENGTH_RECOVERIES = 3
_DEFAULT_ERROR_MESSAGE = "Sorry, I encountered an error calling the AI model."


@dataclass(slots=True)
class AgentRunSpec:
    """
    Configure the parameters for a single agent execution.

    Required:
        initial_messages: Initial message list (system prompt + user input)
        tools: Dict of available tools {name: callable}
        tool_definitions: Tool definitions for LLM function calling
        model: LLM model name
        llm: BaseLLM instance
        max_iterations: Maximum iterations
        max_tool_result_chars: Max chars for tool results

    Optional:
        temperature: Model creativity (0=deterministic, 1=more random)
        max_tokens: Max tokens to generate
        hook: Lifecycle hook for monitoring
        error_message: Custom error message
    """

    initial_messages: list[dict[str, Any]]
    tools: dict[str, Callable[..., Any]]
    tool_definitions: list[dict[str, Any]]
    model: str
    llm: BaseLLM
    max_iterations: int
    max_tool_result_chars: int

    temperature: float | None = None
    max_tokens: int | None = None
    hook: AgentHook | None = None
    error_message: str | None = _DEFAULT_ERROR_MESSAGE
    max_iterations_message: str | None = None
    fail_on_tool_error: bool = False
    injection_callback: Callable[[], Awaitable[list[dict[str, Any]]]] | None = None


@dataclass(slots=True)
class AgentRunResult:
    """Result of a single agent execution."""

    final_content: str | None
    messages: list[dict[str, Any]]
    tools_used: list[str] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    stop_reason: str = "completed"
    error: str | None = None
    tool_events: list[dict[str, str]] = field(default_factory=list)
    had_injections: bool = False


class AgentRunner:
    """
    Run a tool-driven LLM loop.

    This is the core engine for agent-LLM interaction.
    """

    def __init__(self, llm: BaseLLM):
        """
        Initialize AgentRunner.

        Args:
            llm: BaseLLM instance for model interaction
        """
        self.llm = llm

    async def run(self, spec: AgentRunSpec) -> AgentRunResult:
        """Run the agent loop."""
        hook = spec.hook or AgentHook()
        messages = list(spec.initial_messages)
        final_content: str | None = None
        tools_used: list[str] = []
        usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
        error: str | None = None
        stop_reason = "completed"
        tool_events: list[dict[str, str]] = []
        empty_content_retries = 0
        length_recovery_count = 0
        had_injections = False

        for iteration in range(spec.max_iterations):
            context = AgentHookContext(
                iteration=iteration,
                messages=messages,
            )
            await hook.before_iteration(context)

            # Call LLM
            try:
                response_text, tool_calls = await spec.llm.call_with_tools(
                    messages,
                    spec.tool_definitions,
                )
            except Exception as e:
                error = f"LLM call failed: {e}"
                logger.exception("LLM call error on iteration %s", iteration)
                stop_reason = "error"
                final_content = error
                context.final_content = final_content
                context.error = error
                context.stop_reason = stop_reason
                await hook.after_iteration(context)
                break

            # Build response
            raw_usage = {"prompt_tokens": 0, "completion_tokens": 0}
            response = LLMResponse(
                content=response_text,
                tool_calls=tool_calls,
                usage=raw_usage,
                finish_reason="completed" if not tool_calls else "tool_calls",
            )
            self._accumulate_usage(usage, raw_usage)
            context.response = response
            context.usage = dict(raw_usage)
            context.tool_calls = list(tool_calls)

            if tool_calls:
                # Execute tools
                if hook.wants_streaming():
                    await hook.on_stream_end(context, resuming=True)

                # Add assistant message with tool calls
                assistant_msg = {"role": "assistant", "content": response_text or ""}
                if tool_calls:
                    assistant_msg["tool_calls"] = [
                        {"id": tc.id or f"call_{i}", "type": "function",
                         "function": {"name": tc.name, "arguments": str(tc.args)}}
                        for i, tc in enumerate(tool_calls)
                    ]
                messages.append(assistant_msg)
                tools_used.extend(tc.name for tc in tool_calls)

                await hook.before_execute_tools(context)

                # Execute each tool
                results: list[Any] = []
                new_events: list[dict[str, str]] = []
                fatal_error: BaseException | None = None

                for tc in tool_calls:
                    tool_name = tc.name
                    tool_args = tc.args if hasattr(tc, "args") else {}
                    logger.info("Executing tool: %s", tool_name)
                    try:
                        if tool_name not in spec.tools:
                            raise ValueError(f"Unknown tool: {tool_name}")
                        tool_func = spec.tools[tool_name]
                        result = tool_func(**tool_args)
                        results.append(result)
                        new_events.append({
                            "name": tool_name,
                            "status": "ok",
                            "detail": str(result)[:200] if result else "ok",
                        })
                    except Exception as e:
                        logger.exception("Tool %s failed", tool_name)
                        results.append(f"Error: {e}")
                        new_events.append({
                            "name": tool_name,
                            "status": "error",
                            "detail": str(e),
                        })
                        if spec.fail_on_tool_error:
                            fatal_error = e
                            break

                tool_events.extend(new_events)
                context.tool_results = list(results)
                context.tool_events = list(new_events)

                # Add tool results to messages
                for tc, result in zip(tool_calls, results):
                    result_str = self._normalize_tool_result(spec, result)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id or "",
                        "name": tc.name,
                        "content": result_str,
                    })

                if fatal_error is not None:
                    error = f"Tool error: {fatal_error}"
                    final_content = error
                    stop_reason = "tool_error"
                    context.final_content = final_content
                    context.error = error
                    context.stop_reason = stop_reason
                    await hook.after_iteration(context)
                    break

                empty_content_retries = 0
                length_recovery_count = 0
                await hook.after_iteration(context)
                continue

            # No tool calls - final response
            clean = hook.finalize_content(context, response_text)
            if not clean or not clean.strip():
                empty_content_retries += 1
                if empty_content_retries < _MAX_EMPTY_RETRIES:
                    logger.warning(
                        "Empty response on iteration %s (%s/%s), retrying",
                        iteration,
                        empty_content_retries,
                        _MAX_EMPTY_RETRIES,
                    )
                    await hook.after_iteration(context)
                    continue
                final_content = "I couldn't generate a response. Please try again."
                stop_reason = "empty_final_response"
                messages.append({"role": "assistant", "content": final_content})
                context.final_content = final_content
                context.stop_reason = stop_reason
                await hook.after_iteration(context)
                break

            messages.append({"role": "assistant", "content": clean})
            final_content = clean
            context.final_content = final_content
            context.stop_reason = stop_reason
            await hook.after_iteration(context)
            break
        else:
            stop_reason = "max_iterations"
            final_content = (
                spec.max_iterations_message
                or f"Agent reached maximum iterations ({spec.max_iterations})."
            )
            messages.append({"role": "assistant", "content": final_content})

        return AgentRunResult(
            final_content=final_content,
            messages=messages,
            tools_used=tools_used,
            usage=usage,
            stop_reason=stop_reason,
            error=error,
            tool_events=tool_events,
            had_injections=had_injections,
        )

    @staticmethod
    def _normalize_tool_result(spec: AgentRunSpec, result: Any) -> str:
        """Normalize tool result to string, respecting max chars."""
        if result is None:
            return "(no output)"
        text = str(result)
        if len(text) > spec.max_tool_result_chars:
            text = text[:spec.max_tool_result_chars] + f"\n... (truncated to {spec.max_tool_result_chars} chars)"
        return text

    @staticmethod
    def _accumulate_usage(target: dict[str, int], addition: dict[str, int]) -> None:
        for key, value in addition.items():
            target[key] = target.get(key, 0) + value

    def set_llm(self, llm: BaseLLM) -> None:
        """Update the LLM provider."""
        self.llm = llm
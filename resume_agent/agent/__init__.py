"""Agent core module — nanobot architecture migrated to resume-agent."""

# 延迟导入，避免与 main_agent 的循环依赖
def __getattr__(name):
    if name == "ResumeAgent":
        from resume_agent.main_agent import ResumeAgent as _ra
        return _ra
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

from resume_agent.agent.hook import AgentHook, AgentHookContext, CompositeHook, SDKCaptureHook
from resume_agent.agent.context import ContextBuilder
from resume_agent.agent.loop import AgentLoop, TurnState, TurnContext
from resume_agent.agent.progress_hook import AgentProgressHook
from resume_agent.agent.runner import AgentRunner, AgentRunSpec, AgentRunResult
from resume_agent.agent.session import Session, SessionManager
from resume_agent.agent.skills import SkillsLoader
from resume_agent.agent.subagent import SubagentManager, SubagentStatus
from resume_agent.agent.mcp import connect_mcp_servers, MCPToolWrapper
from resume_agent.agent.image_gen import image_placeholder_text, detect_image_generation_intent, extract_image_prompt

__all__ = [
    # Main Agent
    "ResumeAgent",

    # Hook
    "AgentHook",
    "AgentHookContext",
    "CompositeHook",
    "SDKCaptureHook",

    # Context
    "ContextBuilder",

    # Loop
    "AgentLoop",
    "TurnState",
    "TurnContext",

    # Progress
    "AgentProgressHook",

    # Runner
    "AgentRunner",
    "AgentRunSpec",
    "AgentRunResult",

    # Session
    "Session",
    "SessionManager",

    # Skills
    "SkillsLoader",

    # Subagent
    "SubagentManager",
    "SubagentStatus",

    # MCP
    "connect_mcp_servers",
    "MCPToolWrapper",

    # Image Generation
    "image_placeholder_text",
    "detect_image_generation_intent",
    "extract_image_prompt",
]
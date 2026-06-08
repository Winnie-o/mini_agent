"""简历制作Agent - 基于nanobot框架"""

__version__ = "0.1.0"
__author__ = "Your Name"

from .config import settings
from .main_agent import ResumeAgent
from .llm import BaseLLM, LLMConfig, LLMProvider
from .llm.factory import LLMFactory

__all__ = [
    "ResumeAgent",
    "settings",
    "BaseLLM",
    "LLMConfig",
    "LLMProvider",
    "LLMFactory",
]

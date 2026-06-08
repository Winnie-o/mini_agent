"""LLM 基类和配置"""

import os
import json
import logging
from abc import ABC, abstractmethod
from enum import Enum
from typing import Optional, List, Dict, Any, Tuple

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    """支持的 LLM 提供商"""
    OPENAI = "openai"
    CLAUDE = "claude"
    DEEPSEEK = "deepseek"
    QWEN = "qwen"
    LOCAL = "local"


class LLMConfig:
    """LLM 配置类"""
    
    def __init__(
        self,
        provider: LLMProvider = LLMProvider.DEEPSEEK,
        model: str = "deepseek-v4-pro",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_p: float = 1.0,
        frequency_penalty: float = 0.0,
        presence_penalty: float = 0.0,
    ):
        """初始化 LLM 配置
        
        Args:
            provider: LLM 提供商
            model: 模型名称
            api_key: API 密钥
            api_base: API 基础 URL
            temperature: 温度参数 (0-2)
            max_tokens: 最大 token 数
            top_p: Top P 采样参数
            frequency_penalty: 频率惩罚
            presence_penalty: 存在惩罚
        """
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.api_base = api_base
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.top_p = top_p
        self.frequency_penalty = frequency_penalty
        self.presence_penalty = presence_penalty
    
    def __repr__(self):
        return (
            f"LLMConfig(provider={self.provider.value}, "
            f"model={self.model}, temperature={self.temperature})"
        )


class ToolCall:
    """工具调用 - 从 LLM 响应中提取的工具调用"""
    
    def __init__(self, name: str, args: Dict[str, Any], id: str = ""):
        self.name = name
        self.args = args
        self.id = id
    
    def __repr__(self):
        return f"ToolCall(name={self.name}, args={self.args})"


class ToolResult:
    """工具执行结果"""
    
    def __init__(self, tool_call: ToolCall, result: str, success: bool = True):
        self.tool_call = tool_call
        self.result = result
        self.success = success
    
    def __repr__(self):
        return f"ToolResult(success={self.success}, result={self.result[:50]}...)"


class BaseLLM(ABC):
    """LLM 基类"""
    
    def __init__(self, config: LLMConfig):
        """初始化 LLM
        
        Args:
            config: LLM 配置
        """
        self.config = config
        self._history: List[Dict[str, str]] = []
    
    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """调用 LLM 进行对话
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数
            
        Returns:
            模型响应
        """
        pass
    
    @abstractmethod
    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """流式调用 LLM
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数
            
        Yields:
            逐个文本块
        """
        pass
    
    async def call_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        **kwargs
    ) -> Tuple[str, List[ToolCall]]:
        """调用 LLM，支持工具调用（默认实现：尝试解析工具调用）
        
        Args:
            messages: 消息列表
            tools: 工具定义列表（OpenAI tool format）
            **kwargs: 其他参数
            
        Returns:
            (response_text, tool_calls) 元组
        """
        # 默认实现：只返回文本，子类可以覆盖实现工具调用解析
        response = await self.chat(messages, **kwargs)
        return response, []
    
    def add_to_history(self, role: str, content: str):
        """添加消息到对话历史
        
        Args:
            role: 角色 ('user', 'assistant', 'system', 'tool')
            content: 消息内容
        """
        self._history.append({"role": role, "content": content})
    
    def get_history(self) -> List[Dict[str, str]]:
        """获取对话历史
        
        Returns:
            历史消息列表
        """
        return self._history
    
    def clear_history(self):
        """清空对话历史"""
        self._history = []
    
    def get_model_info(self) -> Dict[str, Any]:
        """获取模型信息"""
        return {
            "provider": self.config.provider.value,
            "model": self.config.model,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }


class LLMFactory:
    """LLM 工厂类 - 创建 LLM 实例"""
    
    _providers = {}
    
    @classmethod
    def register(cls, provider: LLMProvider, llm_class: type):
        """注册 LLM 提供商"""
        cls._providers[provider] = llm_class
    
    @classmethod
    def create(cls, config: LLMConfig) -> BaseLLM:
        """创建 LLM 实例
        
        Args:
            config: LLM 配置
            
        Returns:
            LLM 实例
        """
        llm_class = cls._providers.get(config.provider)
        if not llm_class:
            raise ValueError(f"Unsupported provider: {config.provider}")
        
        return llm_class(config)


# 注册默认提供商
def _register_default_providers():
    """注册默认的 LLM 提供商"""
    try:
        from .deepseek_llm import DeepSeekLLM
        LLMFactory.register(LLMProvider.DEEPSEEK, DeepSeekLLM)
    except ImportError:
        pass
    
    try:
        from .openai_llm import OpenAILLM
        LLMFactory.register(LLMProvider.OPENAI, OpenAILLM)
    except ImportError:
        pass
    
    try:
        from .claude_llm import ClaudeLLM
        LLMFactory.register(LLMProvider.CLAUDE, ClaudeLLM)
    except ImportError:
        pass
    
    try:
        from .local_llm import LocalLLM
        LLMFactory.register(LLMProvider.LOCAL, LocalLLM)
    except ImportError:
        pass


# 在模块加载时注册提供商
_register_default_providers()
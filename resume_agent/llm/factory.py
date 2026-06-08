"""LLM 工厂"""

from .base import BaseLLM, LLMConfig, LLMProvider
from .openai_llm import OpenAILLM
from .claude_llm import ClaudeLLM
from .deepseek_llm import DeepSeekLLM
from .local_llm import LocalLLM


class LLMFactory:
    """LLM 工厂类 - 根据配置创建相应的LLM实例"""
    
    _providers = {
        LLMProvider.OPENAI: OpenAILLM,
        LLMProvider.CLAUDE: ClaudeLLM,
        LLMProvider.DEEPSEEK: DeepSeekLLM,
        LLMProvider.LOCAL: LocalLLM,
    }
    
    @classmethod
    def create(cls, config: LLMConfig) -> BaseLLM:
        """创建 LLM 实例
        
        Args:
            config: LLM 配置
            
        Returns:
            LLM 实例
        """
        
        provider_class = cls._providers.get(config.provider)
        if not provider_class:
            raise ValueError(f"不支持的 LLM 提供商: {config.provider}")
        
        return provider_class(config)
    
    @classmethod
    def register_provider(
        cls,
        provider: LLMProvider,
        provider_class: type
    ):
        """注册自定义提供商
        
        Args:
            provider: 提供商枚举值
            provider_class: 提供商实现类
        """
        cls._providers[provider] = provider_class

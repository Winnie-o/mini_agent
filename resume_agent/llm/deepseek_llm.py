import os
import json
import logging
import sys
from typing import Optional, List, Dict, Any, Tuple

from .base import BaseLLM, LLMConfig, LLMProvider, ToolCall

logger = logging.getLogger(__name__)


# ============================================================
# 修复 httpx 在 Python 3.14+ 中 header 编码 ASCII 的问题
# 当 header 值包含非 ASCII 字符时（如中文、特殊符号），
# httpx 默认使用 ascii 编码会抛出 UnicodeEncodeError。
# ============================================================
def _patch_httpx_encoding():
    """Monkey-patch httpx.Headers 以强制使用 UTF-8 编码"""
    try:
        import httpx
        import httpx._models

        original_init = httpx._models.Headers.__init__

        def patched_init(self, *args, encoding=None, **kwargs):
            if encoding is None:
                encoding = "utf-8"
            original_init(self, *args, encoding=encoding, **kwargs)

        httpx._models.Headers.__init__ = patched_init
        logger.debug("httpx.Headers 已打补丁：强制使用 UTF-8 编码")
    except Exception as e:
        logger.warning(f"httpx 编码补丁失败（非致命）: {e}")


def _patch_normalize_header_value():
    """备用方案：直接修补 httpx._normalize_header_value"""
    try:
        import httpx._models

        # 先尝试设置模块级默认编码
        if hasattr(httpx._models, 'DEFAULT_ENCODING'):
            httpx._models.DEFAULT_ENCODING = "utf-8"

        # 获取原始函数
        original_normalize = httpx._models._normalize_header_value

        def patched_normalize(value, encoding=None):
            if encoding is None:
                encoding = "utf-8"
            return original_normalize(value, encoding)

        httpx._models._normalize_header_value = patched_normalize
        logger.debug("httpx._normalize_header_value 已打补丁：强制使用 UTF-8 编码")
    except Exception as e:
        logger.warning(f"httpx 编码补丁（备用方案）失败（非致命）: {e}")


# 应用补丁
_patch_httpx_encoding()
_patch_normalize_header_value()


# DeepSeek 推理模型列表（这些模型必须在 API 调用中传入
# reasoning_effort 和 extra_body={"thinking": {"type": "enabled"}}）
_DEEPSEEK_REASONING_MODELS = frozenset({
    "deepseek-v4-pro",
    "deepseek-v4",
    "deepseek-reasoner",
    "deepseek-r1",
})


def _is_reasoning_model(model: str) -> bool:
    """检测模型是否为 DeepSeek 推理模型"""
    slug = model.lower().strip()
    # 处理带 provider 前缀的模型名，如 "deepseek/deepseek-v4-pro"
    if "/" in slug:
        slug = slug.rsplit("/", 1)[-1]
    return slug in _DEEPSEEK_REASONING_MODELS or any(
        slug.startswith(t) for t in _DEEPSEEK_REASONING_MODELS
    )


class DeepSeekLLM(BaseLLM):
    """DeepSeek API 大模型集成（完整支持推理模式 + 工具调用）"""
    
    def __init__(self, config: LLMConfig):
        """初始化 DeepSeek
        
        Args:
            config: LLM 配置对象
        """
        super().__init__(config)
        
        # 获取 API Key（延迟检查，等到实际调用时再检查）
        self.api_key = config.api_key or os.getenv("DEEPSEEK_API_KEY")
        
        # 初始化 OpenAI 客户端（DeepSeek 兼容 OpenAI API）
        try:
            from openai import OpenAI
            self._client_class = OpenAI
        except ImportError:
            raise ImportError("请安装 openai SDK: pip install openai")
        
        self._client = None  # 延迟初始化客户端
    
    @property
    def client(self):
        """获取 OpenAI 客户端实例（延迟初始化）"""
        if self._client is None:
            if not self.api_key:
                raise ValueError(
                    "DeepSeek API key not found. "
                    "Set DEEPSEEK_API_KEY environment variable or pass api_key in config."
                )
            
            # 清理 API Key 中的不可见字符（如 Unicode 零宽字符、特殊引号等）
            cleaned_key = self.api_key.strip()
            
            # 去除包裹 key 的引号（如 'sk-xxx' 或 "sk-xxx"）
            if len(cleaned_key) >= 2:
                first, last = cleaned_key[0], cleaned_key[-1]
                if (first == last) and first in ("'", '"'):
                    cleaned_key = cleaned_key[1:-1]
            
            # 替换可能被误粘贴的特殊 Unicode 字符
            cleaned_key = cleaned_key.replace('\u2018', "'").replace('\u2019', "'")
            cleaned_key = cleaned_key.replace('\u201c', '"').replace('\u201d', '"')
            cleaned_key = cleaned_key.replace('\u2013', '-').replace('\u2014', '--')
            cleaned_key = cleaned_key.replace('\u00a0', ' ')  # 不间断空格

            # 去除 key 内容中残留的引号和空格（常见粘贴错误）
            cleaned_key = cleaned_key.strip().strip("'\"").strip()
            
            # 调试输出（mask 掉中间部分只保留前后几位）
            if cleaned_key:
                masked = cleaned_key[:6] + '****' + cleaned_key[-4:] if len(cleaned_key) > 12 else cleaned_key
                logger.debug(f"DeepSeek API Key 已清理: '{masked}' (原始长度: {len(self.api_key)}, 清理后: {len(cleaned_key)})")
            
            self._client = self._client_class(
                api_key=cleaned_key,
                base_url=self.config.api_base or "https://api.deepseek.com"
            )
        
        return self._client
    
    def _get_extra_kwargs(self) -> Dict[str, Any]:
        """自动检测模型是否需要推理参数，返回需要传入的额外 kwargs
        
        DeepSeek 推理模型（deepseek-v4-pro 等）需要在 API 调用中传入：
          - reasoning_effort="high"
          - extra_body={"thinking": {"type": "enabled"}}
        """
        kwargs = {}
        if _is_reasoning_model(self.config.model):
            kwargs["reasoning_effort"] = "high"
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
        return kwargs
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """调用 DeepSeek API（自动适配推理模型）
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数（如 reasoning_effort, extra_body 等）
            
        Returns:
            模型响应
        """
        try:
            # 构建消息
            all_messages = []
            
            if system_prompt:
                all_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            all_messages.extend(messages)
            
            # 合并推理模型需要的额外参数
            api_kwargs = dict(kwargs)
            auto_kwargs = self._get_extra_kwargs()
            for key, value in auto_kwargs.items():
                api_kwargs.setdefault(key, value)
            
            # 调用 API
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=all_messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=False,
                **api_kwargs
            )
            
            # 提取响应内容（优先取 reasoning_content 再取 content）
            message = response.choices[0].message
            content = message.content
            
            # 如果是推理模型且有 reasoning_content，合并显示
            if not content and hasattr(message, 'reasoning_content') and message.reasoning_content:
                content = message.reasoning_content
            elif hasattr(message, 'reasoning_content') and message.reasoning_content:
                content = f"[思考过程]\n{message.reasoning_content}\n\n[回答]\n{content}"
            
            return content
        
        except Exception as e:
            logger.error(f"DeepSeek API 调用失败: {e}")
            raise
    
    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """流式调用 DeepSeek API（自动适配推理模型）
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数
            
        Yields:
            逐个文本块
        """
        try:
            # 构建消息
            all_messages = []
            
            if system_prompt:
                all_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            all_messages.extend(messages)
            
            # 合并推理模型需要的额外参数
            api_kwargs = dict(kwargs)
            auto_kwargs = self._get_extra_kwargs()
            for key, value in auto_kwargs.items():
                api_kwargs.setdefault(key, value)
            
            # 流式调用
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=all_messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=True,
                **api_kwargs
            )
            
            for chunk in response:
                delta = chunk.choices[0].delta
                # 优先输出 content
                if delta.content:
                    yield delta.content
                # 如果有 reasoning_content 且无 content，输出推理内容
                elif hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                    yield delta.reasoning_content
        
        except Exception as e:
            logger.error(f"DeepSeek 流式 API 调用失败: {e}")
            raise
    
    async def call_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        **kwargs
    ) -> Tuple[str, List[ToolCall]]:
        """调用 DeepSeek API，支持工具/函数调用
        
        Args:
            messages: 消息列表
            tools: OpenAI 格式的工具定义列表
            **kwargs: 其他参数
            
        Returns:
            (response_text, tool_calls) 元组
        """
        try:
            all_messages = []
            
            # 从消息列表中提取 system prompt
            system_prompt = None
            remaining = []
            for msg in messages:
                if msg.get("role") == "system":
                    system_prompt = msg["content"]
                else:
                    remaining.append(msg)
            
            if system_prompt:
                all_messages.append({"role": "system", "content": system_prompt})
            all_messages.extend(remaining)
            
            # 合并推理模型需要的额外参数
            api_kwargs = dict(kwargs)
            auto_kwargs = self._get_extra_kwargs()
            for key, value in auto_kwargs.items():
                api_kwargs.setdefault(key, value)
            
            # 转换为 OpenAI 工具格式
            openai_tools = []
            for tool in tools:
                openai_tool = {
                    "type": "function",
                    "function": {
                        "name": tool.get("name", "unknown"),
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                    }
                }
                openai_tools.append(openai_tool)
            
            # 调用 API
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=all_messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=False,
                tools=openai_tools,
                tool_choice="auto",
                **api_kwargs
            )
            
            message = response.choices[0].message
            content = message.content or ""
            tool_calls_raw = message.tool_calls
            
            # 解析工具调用
            tool_calls: List[ToolCall] = []
            if tool_calls_raw:
                for tc in tool_calls_raw:
                    try:
                        args = json.loads(tc.function.arguments) if tc.function.arguments else {}
                    except json.JSONDecodeError:
                        args = {}
                    tool_calls.append(ToolCall(
                        name=tc.function.name,
                        args=args,
                        id=tc.id,
                    ))
            
            return content, tool_calls
        
        except Exception as e:
            logger.error(f"DeepSeek 工具调用 API 失败: {e}")
            raise
    
    async def batch_chat(
        self,
        messages_list: List[List[Dict[str, str]]],
        system_prompt: Optional[str] = None,
    ) -> List[str]:
        """批量调用 API
        
        Args:
            messages_list: 消息列表的列表
            system_prompt: 系统提示词
            
        Returns:
            响应列表
        """
        responses = []
        for messages in messages_list:
            response = await self.chat(messages, system_prompt)
            responses.append(response)
        return responses
    
    async def reasoning_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        reasoning_effort: str = "high",
        **kwargs
    ) -> Dict[str, Any]:
        """使用推理模式调用 DeepSeek API
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            reasoning_effort: 推理强度 (low, medium, high)
            **kwargs: 其他参数
            
        Returns:
            包含 thinking 和 content 的字典
        """
        try:
            all_messages = []
            
            if system_prompt:
                all_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            all_messages.extend(messages)
            
            # 使用推理模式
            response = self.client.chat.completions.create(
                model=self.config.model,
                messages=all_messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=False,
                reasoning_effort=reasoning_effort,
                extra_body={"thinking": {"type": "enabled"}},
                **kwargs
            )
            
            # 提取思考过程和回复
            message = response.choices[0].message
            result = {
                "content": message.content or "",
                "thinking": None,
            }
            
            # DeepSeek 返回的思考过程（如果有）
            if hasattr(message, 'reasoning_content') and message.reasoning_content:
                result["thinking"] = message.reasoning_content
            elif hasattr(message, 'thinking') and message.thinking:
                result["thinking"] = message.thinking
            
            return result
        
        except Exception as e:
            logger.error(f"DeepSeek 推理模式调用失败: {e}")
            raise
"""OpenAI LLM 实现"""

import os
import json
from typing import Optional, Dict, Any, List
import httpx

from .base import BaseLLM, LLMConfig, ToolCall


class OpenAILLM(BaseLLM):
    """OpenAI LLM 实现（兼容 OpenAI 和兼容 API）"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        
        # 获取 API Key
        self.api_key = config.api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("未提供 OpenAI API Key，请设置 OPENAI_API_KEY 环境变量")
        
        # 设置 API 地址
        self.api_base = config.api_base or os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        self.model = config.model or "gpt-3.5-turbo"
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> str:
        """生成文本"""
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "top_p": self.config.top_p,
            "frequency_penalty": self.config.frequency_penalty,
            "presence_penalty": self.config.presence_penalty,
        }
        
        # 如果有工具，添加到请求中
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": tool
                } for tool in tools
            ]
        
        payload.update(kwargs)
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    f"{self.api_base}/chat/completions",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                result = response.json()
                
                # 提取文本
                if result.get("choices"):
                    message = result["choices"][0].get("message", {})
                    return message.get("content", "")
                return ""
        except Exception as e:
            raise Exception(f"OpenAI API 调用失败: {e}")
    
    async def call_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        **kwargs
    ) -> tuple[str, Optional[List[ToolCall]]]:
        """带工具调用的生成"""
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": [
                {
                    "type": "function",
                    "function": tool
                } for tool in tools
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "tool_choice": "auto",
        }
        
        payload.update(kwargs)
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    f"{self.api_base}/chat/completions",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                result = response.json()
                
                # 解析响应
                message = result["choices"][0].get("message", {})
                content = message.get("content", "")
                
                # 解析工具调用
                tool_calls = []
                if "tool_calls" in message:
                    for tool_call in message["tool_calls"]:
                        if tool_call.get("type") == "function":
                            function = tool_call.get("function", {})
                            tool_name = function.get("name", "")
                            arguments = json.loads(function.get("arguments", "{}"))
                            tool_calls.append(ToolCall(tool_name, arguments))
                
                return content, tool_calls if tool_calls else None
        except Exception as e:
            raise Exception(f"OpenAI Tool Call 失败: {e}")

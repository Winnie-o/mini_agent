"""Claude LLM 实现"""

import os
import json
from typing import Optional, Dict, Any, List
import httpx

from .base import BaseLLM, LLMConfig, ToolCall


class ClaudeLLM(BaseLLM):
    """Claude LLM 实现（Anthropic）"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        
        # 获取 API Key
        self.api_key = config.api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("未提供 Anthropic API Key，请设置 ANTHROPIC_API_KEY 环境变量")
        
        # 设置 API 地址
        self.api_base = config.api_base or "https://api.anthropic.com"
        self.model = config.model or "claude-3-sonnet-20240229"
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> str:
        """生成文本"""
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "max_tokens": self.config.max_tokens,
            "messages": messages,
            "temperature": self.config.temperature,
        }
        
        # 如果有工具，添加到请求中
        if tools:
            payload["tools"] = tools
        
        payload.update(kwargs)
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    f"{self.api_base}/v1/messages",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                result = response.json()
                
                # 提取文本
                if result.get("content"):
                    for block in result["content"]:
                        if block.get("type") == "text":
                            return block.get("text", "")
                return ""
        except Exception as e:
            raise Exception(f"Claude API 调用失败: {e}")
    
    async def call_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        **kwargs
    ) -> tuple[str, Optional[List[ToolCall]]]:
        """带工具调用的生成"""
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "max_tokens": self.config.max_tokens,
            "messages": messages,
            "tools": tools,
            "temperature": self.config.temperature,
        }
        
        payload.update(kwargs)
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    f"{self.api_base}/v1/messages",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                result = response.json()
                
                # 解析响应
                content = ""
                tool_calls = []
                
                if result.get("content"):
                    for block in result["content"]:
                        if block.get("type") == "text":
                            content = block.get("text", "")
                        elif block.get("type") == "tool_use":
                            tool_name = block.get("name", "")
                            arguments = block.get("input", {})
                            tool_calls.append(ToolCall(tool_name, arguments))
                
                return content, tool_calls if tool_calls else None
        except Exception as e:
            raise Exception(f"Claude Tool Call 失败: {e}")

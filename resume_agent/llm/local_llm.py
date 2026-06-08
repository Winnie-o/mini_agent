"""本地 LLM 实现"""

from typing import Optional, Dict, Any, List
from .base import BaseLLM, LLMConfig, ToolCall


class LocalLLM(BaseLLM):
    """本地 LLM 实现（支持 Ollama、Llama.cpp 等）"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.api_base = config.api_base or "http://localhost:11434"
        self.model = config.model or "llama2"
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ) -> str:
        """生成文本 (需要 httpx)"""
        
        import httpx
        
        # 构造提示词
        prompt = self._format_messages(messages, tools)
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "temperature": self.config.temperature,
            "num_predict": self.config.max_tokens,
        }
        
        payload.update(kwargs)
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                response = await client.post(
                    f"{self.api_base}/api/generate",
                    json=payload,
                    timeout=None  # 本地模型可能比较慢
                )
                response.raise_for_status()
                
                # 读取流式响应
                text = ""
                async for line in response.aiter_lines():
                    if line:
                        import json
                        try:
                            data = json.loads(line)
                            text += data.get("response", "")
                        except:
                            pass
                
                return text
        except Exception as e:
            raise Exception(f"本地 LLM 调用失败: {e}")
    
    async def call_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        **kwargs
    ) -> tuple[str, Optional[List[ToolCall]]]:
        """带工具调用的生成"""
        
        # 本地模型可能不支持工具调用，返回生成的文本和 None
        text = await self.generate(messages, tools, **kwargs)
        
        # 尝试从文本中解析工具调用
        # 格式: <tool>tool_name</tool> <args>{"param": "value"}</args>
        tool_calls = self._parse_tool_calls(text)
        
        return text, tool_calls if tool_calls else None
    
    def _format_messages(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """将消息格式化为提示词"""
        
        prompt = ""
        
        # 添加工具描述
        if tools:
            prompt += "可用工具:\n"
            for tool in tools:
                prompt += f"- {tool.get('name')}: {tool.get('description', '')}\n"
            prompt += "\n"
        
        # 添加对话历史
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            
            if role == "user":
                prompt += f"User: {content}\n"
            elif role == "assistant":
                prompt += f"Assistant: {content}\n"
        
        prompt += "Assistant: "
        
        return prompt
    
    def _parse_tool_calls(self, text: str) -> Optional[List[ToolCall]]:
        """从文本中解析工具调用"""
        
        import re
        import json
        
        tool_calls = []
        
        # 匹配 <tool>name</tool> <args>{...}</args> 格式
        pattern = r'<tool>(.*?)</tool>\s*<args>(.*?)</args>'
        matches = re.findall(pattern, text, re.DOTALL)
        
        for tool_name, args_str in matches:
            try:
                args = json.loads(args_str)
                tool_calls.append(ToolCall(tool_name.strip(), args))
            except:
                pass
        
        return tool_calls if tool_calls else None

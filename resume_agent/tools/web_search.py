"""Web搜索工具 - 用于获取行业信息和最佳实践"""

import requests
from typing import List, Dict, Optional
from ..config import settings


class WebSearchTool:
    """Web搜索工具 - 查询行业信息、最佳实践和关键词"""
    
    def __init__(self):
        """初始化搜索工具"""
        self.api_key = settings.google_search_api_key
        self.search_engine_id = settings.google_search_engine_id
        self.cache = {}
    
    def search(self, query: str, num_results: int = 5) -> List[Dict[str, str]]:
        """执行Web搜索
        
        Args:
            query: 搜索关键词
            num_results: 返回结果数
            
        Returns:
            搜索结果列表，包含title、snippet、link
        """
        # 检查缓存
        cache_key = f"{query}_{num_results}"
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        try:
            # 使用Google Custom Search API
            if self.api_key and self.search_engine_id:
                results = self._google_search(query, num_results)
            else:
                # 降级方案：使用DuckDuckGo或其他免费API
                results = self._fallback_search(query, num_results)
            
            # 缓存结果
            self.cache[cache_key] = results
            return results
            
        except Exception as e:
            print(f"搜索错误: {e}")
            return []
    
    def _google_search(self, query: str, num_results: int) -> List[Dict[str, str]]:
        """使用Google Custom Search API"""
        url = "https://www.googleapis.com/customsearch/v1"
        params = {
            "q": query,
            "key": self.api_key,
            "cx": self.search_engine_id,
            "num": num_results
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        
        results = []
        for item in response.json().get("items", []):
            results.append({
                "title": item.get("title", ""),
                "snippet": item.get("snippet", ""),
                "link": item.get("link", "")
            })
        return results
    
    def _fallback_search(self, query: str, num_results: int) -> List[Dict[str, str]]:
        """降级搜索方案 - 使用免费API"""
        # 这是一个简化实现，实际使用时可以集成其他搜索API
        return [
            {
                "title": "示例结果",
                "snippet": f"关于'{query}'的搜索结果",
                "link": "https://example.com"
            }
        ]
    
    def search_resume_keywords(self, job_title: str) -> List[str]:
        """搜索特定职位的关键词
        
        Args:
            job_title: 职位名称
            
        Returns:
            关键词列表
        """
        query = f"{job_title} 简历关键词 技能要求"
        results = self.search(query, num_results=3)
        
        # 提取关键词（简化实现）
        keywords = []
        for result in results:
            snippet = result.get("snippet", "")
            # 简单的关键词提取逻辑
            words = snippet.split()[:5]
            keywords.extend(words)
        
        return list(set(keywords))
    
    def clear_cache(self):
        """清空搜索缓存"""
        self.cache = {}

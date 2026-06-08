"""内存管理 - 用户数据持久化"""

import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from ..config import settings


class MemoryManager:
    """用户记忆管理类 - 负责用户数据的持久化和检索"""
    
    def __init__(self, user_id: str):
        """初始化内存管理器
        
        Args:
            user_id: 用户ID
        """
        self.user_id = user_id
        self.user_data_path = settings.user_data_dir / f"{user_id}.json"
        self._ensure_user_data()
    
    def _ensure_user_data(self):
        """确保用户数据文件存在"""
        if not self.user_data_path.exists():
            default_data = {
                "user_id": self.user_id,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "user_data": {},
                "resume_drafts": [],
                "preferences": {},
                "conversation_history": [],
                "search_cache": {}
            }
            self.save_data(default_data)
    
    def load_data(self) -> Dict[str, Any]:
        """加载用户数据"""
        try:
            with open(self.user_data_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            self._ensure_user_data()
            return self.load_data()
        except json.JSONDecodeError:
            return self._default_data()
    
    def save_data(self, data: Dict[str, Any]):
        """保存用户数据"""
        data['updated_at'] = datetime.now().isoformat()
        with open(self.user_data_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def get_user_info(self) -> Dict[str, Any]:
        """获取用户基本信息"""
        data = self.load_data()
        return data.get("user_data", {})
    
    def set_user_info(self, info: Dict[str, Any]):
        """设置用户基本信息"""
        data = self.load_data()
        data["user_data"].update(info)
        self.save_data(data)
    
    def add_resume_draft(self, draft: Dict[str, Any]):
        """添加简历草稿"""
        data = self.load_data()
        draft['created_at'] = datetime.now().isoformat()
        data["resume_drafts"].append(draft)
        self.save_data(data)
    
    def get_resume_drafts(self) -> list:
        """获取所有简历草稿"""
        data = self.load_data()
        return data.get("resume_drafts", [])
    
    def add_conversation(self, role: str, content: str):
        """添加对话记录"""
        data = self.load_data()
        data["conversation_history"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        self.save_data(data)
    
    def get_conversation_history(self, limit: Optional[int] = None) -> list:
        """获取对话历史"""
        data = self.load_data()
        history = data.get("conversation_history", [])
        if limit:
            return history[-limit:]
        return history
    
    def set_preference(self, key: str, value: Any):
        """设置用户偏好"""
        data = self.load_data()
        data["preferences"][key] = value
        self.save_data(data)
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """获取用户偏好"""
        data = self.load_data()
        return data.get("preferences", {}).get(key, default)
    
    def clear_all(self):
        """清空所有用户数据"""
        self._ensure_user_data()
    
    @staticmethod
    def _default_data() -> Dict[str, Any]:
        """获取默认数据结构"""
        return {
            "user_id": "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "user_data": {},
            "resume_drafts": [],
            "preferences": {},
            "conversation_history": [],
            "search_cache": {}
        }

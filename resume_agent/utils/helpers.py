"""辅助函数"""

import json
from pathlib import Path
from typing import Any, Optional


def load_json(file_path: str) -> Optional[dict]:
    """加载JSON文件
    
    Args:
        file_path: 文件路径
        
    Returns:
        JSON数据或None
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载JSON失败: {e}")
        return None


def save_json(file_path: str, data: dict) -> bool:
    """保存JSON文件
    
    Args:
        file_path: 文件路径
        data: 数据
        
    Returns:
        是否成功
    """
    try:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        print(f"保存JSON失败: {e}")
        return False


def sanitize_path(path: str) -> str:
    """清理路径，防止路径遍历攻击
    
    Args:
        path: 原始路径
        
    Returns:
        清理后的路径
    """
    # 移除 ../ 和其他危险字符
    path = path.replace('..', '').replace('~', '')
    
    # 确保不以 / 开头
    if path.startswith('/'):
        path = path[1:]
    
    return path

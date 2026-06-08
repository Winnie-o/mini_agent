#!/usr/bin/env python3
"""启动API服务器脚本"""

import asyncio
import uvicorn
import sys
from pathlib import Path

# 确保能找到resume_agent模块
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from resume_agent.api.server import app
from resume_agent.config import settings


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 简历制作Agent API 服务启动")
    print("=" * 60)
    print(f"📍 地址: http://{settings.api_host}:{settings.api_port}")
    print(f"📚 文档: http://{settings.api_host}:{settings.api_port}/docs")
    print(f"🔧 ReDoc: http://{settings.api_host}:{settings.api_port}/redoc")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_debug,
        log_level="info"
    )


if __name__ == "__main__":
    main()

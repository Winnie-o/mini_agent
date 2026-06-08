"""CLI模式启动脚本"""

import asyncio
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from resume_agent import ResumeAgent


async def main():
    """交互式CLI模式"""
    print("=" * 60)
    print("📝 简历制作Agent - CLI模式")
    print("=" * 60)
    print("输入 'quit' 退出")
    print("输入 'info' 查看用户信息")
    print("输入 'resumes' 查看所有简历")
    print("=" * 60)
    
    user_id = input("请输入你的用户ID (默认: user001): ").strip() or "user001"
    agent = ResumeAgent(user_id=user_id)
    
    print(f"\n👋 欢迎, {user_id}!")
    print(f"✨ {agent.system_prompt[:100]}...\n")
    
    while True:
        try:
            user_input = input("你: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() == 'quit':
                print("👋 再见!")
                break
            
            elif user_input.lower() == 'info':
                info = agent.get_user_info()
                print(f"用户信息: {info}\n")
                continue
            
            elif user_input.lower() == 'resumes':
                resumes = agent.file_ops.list_user_resumes(user_id)
                print(f"你的简历: {resumes}\n")
                continue
            
            # 运行Agent
            response = await agent.run(user_input)
            print(f"Agent: {response}\n")
            
        except KeyboardInterrupt:
            print("\n👋 已中断")
            break
        except Exception as e:
            print(f"❌ 错误: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())

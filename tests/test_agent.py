"""Agent核心功能测试"""

import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from resume_agent import ResumeAgent
from resume_agent.core.memory_manager import MemoryManager
from resume_agent.core.prompts import SystemPrompts


def test_agent_initialization():
    """测试Agent初始化"""
    print("\n" + "="*60)
    print("📋 Test 1: Agent初始化")
    print("="*60)
    
    try:
        agent = ResumeAgent(user_id="test_user_001")
        print("✅ Agent创建成功")
        print(f"   用户ID: {agent.user_id}")
        print(f"   工具数量: {len(agent.tools)}")
        print(f"   可用工具: {', '.join(list(agent.get_available_tools().keys())[:3])}...")
        return agent
    except Exception as e:
        print(f"❌ Agent创建失败: {e}")
        return None


def test_memory_system(agent):
    """测试Memory系统"""
    print("\n" + "="*60)
    print("💾 Test 2: Memory系统")
    print("="*60)
    
    try:
        # 保存用户信息
        user_info = {
            "name": "张三",
            "email": "zhangsan@example.com",
            "phone": "13800138000",
            "job_target": "Python高级工程师",
            "years_experience": 5,
            "skills": ["Python", "FastAPI", "SQLAlchemy", "Docker"]
        }
        
        agent.save_user_info(user_info)
        print("✅ 用户信息保存成功")
        
        # 读取用户信息
        retrieved_info = agent.get_user_info()
        print(f"✅ 用户信息读取成功")
        print(f"   姓名: {retrieved_info.get('name')}")
        print(f"   职位目标: {retrieved_info.get('job_target')}")
        print(f"   技能: {retrieved_info.get('skills')}")
        
        # 添加对话记录
        agent.add_message("user", "请帮我制作一份简历")
        agent.add_message("assistant", "我会帮你制作一份专业的简历。")
        print("✅ 对话记录保存成功")
        
        # 读取对话历史
        history = agent.get_conversation_history(limit=5)
        print(f"✅ 对话历史读取成功 (共{len(history)}条)")
        
        return True
    except Exception as e:
        print(f"❌ Memory系统测试失败: {e}")
        return False


def test_tools(agent):
    """测试工具功能"""
    print("\n" + "="*60)
    print("🛠️  Test 3: 工具功能")
    print("="*60)
    
    try:
        # 测试Web搜索工具
        print("\n📍 子测试1: Web搜索工具")
        results = agent.execute_tool("search_keywords", job_title="Python工程师")
        print(f"✅ Web搜索工具成功 (返回{len(results) if results else 0}个关键词)")
        
        # 测试文件操作工具
        print("\n📍 子测试2: 文件操作工具")
        test_path = agent.file_ops.resume_dir / "test.md"
        write_result = agent.execute_tool("write_file", file_path=str(test_path), content="# 测试简历\n\n测试内容")
        print(f"✅ 文件写入工具成功")
        
        read_result = agent.execute_tool("read_file", file_path=str(test_path))
        if read_result and "测试简历" in read_result:
            print(f"✅ 文件读取工具成功")
        
        # 清理测试文件
        import os
        if os.path.exists(test_path):
            os.remove(test_path)
        
        # 测试代码执行工具
        print("\n📍 子测试3: 代码执行工具")
        test_data = {"name": "张三", "age": 28}
        transform_code = "data['age'] = data['age'] + 1"
        result = agent.execute_tool("json_transform", data=test_data, transform_code=transform_code)
        print(f"✅ JSON转换工具成功 (年龄: {result.get('age')})")
        
        return True
    except Exception as e:
        print(f"❌ 工具测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_system_prompt():
    """测试System Prompt"""
    print("\n" + "="*60)
    print("📝 Test 4: System Prompt")
    print("="*60)
    
    try:
        prompt = SystemPrompts.get_system_prompt()
        print("✅ System Prompt加载成功")
        print(f"   长度: {len(prompt)} 字符")
        print(f"   内容预览: {prompt[:100]}...")
        
        # 测试带内存的System Prompt
        prompt_with_memory = SystemPrompts.get_prompt_with_memory("用户已有2份简历草稿")
        print("✅ 带内存上下文的Prompt生成成功")
        return True
    except Exception as e:
        print(f"❌ System Prompt测试失败: {e}")
        return False


def test_resume_draft(agent):
    """测试简历草稿保存"""
    print("\n" + "="*60)
    print("📄 Test 5: 简历草稿保存")
    print("="*60)
    
    try:
        # 创建简历内容
        resume_content = """# 我的简历

## 个人信息
- 姓名: 张三
- 邮箱: zhangsan@example.com
- 电话: 13800138000

## 工作经历
- Python工程师 at 某公司 (2020-2024)
  主要负责后端开发和系统优化

## 教育背景
- 计算机科学与技术 (2016-2020)

## 技能
- Python, FastAPI, SQLAlchemy
- Docker, Kubernetes
"""
        
        file_path = agent.save_resume_draft(resume_content, format="markdown")
        print(f"✅ Markdown简历保存成功")
        print(f"   文件: {Path(file_path).name}")
        
        # 测试JSON格式
        resume_json = {
            "name": "张三",
            "email": "zhangsan@example.com",
            "experience": [
                {"position": "Python工程师", "company": "某公司", "duration": "2020-2024"}
            ],
            "skills": ["Python", "FastAPI"]
        }
        
        json_path = agent.save_resume_draft(resume_json, format="json")
        print(f"✅ JSON简历保存成功")
        print(f"   文件: {Path(json_path).name}")
        
        # 列出所有简历
        resumes = agent.file_ops.list_user_resumes(agent.user_id)
        print(f"✅ 已保存的简历: {len(resumes)}份")
        
        return True
    except Exception as e:
        print(f"❌ 简历草稿测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🚀 "*20)
    print("开始运行Agent核心功能测试")
    print("🚀 "*20)
    
    # Test 1: Agent初始化
    agent = test_agent_initialization()
    if not agent:
        print("\n❌ Agent初始化失败，停止测试")
        return
    
    # Test 2: Memory系统
    test_memory_system(agent)
    
    # Test 3: 工具功能
    test_tools(agent)
    
    # Test 4: System Prompt
    test_system_prompt()
    
    # Test 5: 简历草稿保存
    test_resume_draft(agent)
    
    print("\n" + "="*60)
    print("✨ 所有测试完成！")
    print("="*60)
    print("\n📚 下一步:")
    print("1. 根据需要修改System Prompt")
    print("2. 集成nanobot的Agent Runner")
    print("3. 启动API服务: python3 scripts/run_api.py")
    print("4. 启动CLI模式: python3 scripts/run_cli.py")
    print("\n")


if __name__ == "__main__":
    run_all_tests()

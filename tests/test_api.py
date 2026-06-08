"""FastAPI测试脚本 - 验证所有API端点"""

import asyncio
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from resume_agent.api.schemas import ChatRequest, ChatResponse, UserInfoRequest, ResumeGenerateRequest
from resume_agent.api.server import create_app


async def test_api_endpoints():
    """测试API端点"""
    print("\n" + "="*60)
    print("🌐 FastAPI 端点测试")
    print("="*60)
    
    app = create_app()
    
    # 测试1: 健康检查
    print("\n📍 Test 1: 健康检查")
    from starlette.testclient import TestClient
    client = TestClient(app)
    
    response = client.get("/health")
    print(f"   状态码: {response.status_code}")
    print(f"   响应: {response.json()}")
    assert response.status_code == 200, "健康检查失败"
    print("   ✅ 健康检查成功")
    
    # 测试2: 获取可用工具
    print("\n📍 Test 2: 获取可用工具")
    response = client.get("/tools")
    data = response.json()
    print(f"   工具数量: {data['total']}")
    print(f"   工具列表: {', '.join(list(data['tools'].keys())[:3])}...")
    assert response.status_code == 200, "获取工具失败"
    print("   ✅ 工具查询成功")
    
    # 测试3: 设置用户信息
    print("\n📍 Test 3: 设置用户信息")
    user_info = UserInfoRequest(
        user_id="api_test_user",
        name="李四",
        email="lisi@example.com",
        job_target="数据工程师",
        years_experience=4,
        skills=["Python", "SQL", "Spark"]
    )
    response = client.post("/user/info", json=user_info.dict())
    print(f"   状态码: {response.status_code}")
    print(f"   响应: {response.json()}")
    assert response.status_code == 200, "设置用户信息失败"
    print("   ✅ 用户信息设置成功")
    
    # 测试4: 获取用户信息
    print("\n📍 Test 4: 获取用户信息")
    response = client.get("/user/info/api_test_user")
    data = response.json()
    print(f"   用户姓名: {data['info'].get('name')}")
    print(f"   职位目标: {data['info'].get('job_target')}")
    assert response.status_code == 200, "获取用户信息失败"
    print("   ✅ 用户信息获取成功")
    
    # 测试5: 对话接口
    print("\n📍 Test 5: 对话接口")
    chat_request = ChatRequest(
        user_id="api_test_user",
        message="你好，我是一名4年经验的数据工程师，想要优化我的简历"
    )
    response = client.post("/chat", json=chat_request.dict())
    print(f"   状态码: {response.status_code}")
    data = response.json()
    print(f"   回复预览: {data['message'][:100]}...")
    assert response.status_code == 200, "对话失败"
    print("   ✅ 对话接口成功")
    
    # 测试6: 生成简历
    print("\n📍 Test 6: 生成简历")
    resume_request = ResumeGenerateRequest(
        user_id="api_test_user",
        job_title="数据工程师",
        resume_format="markdown",
        optimize=True
    )
    response = client.post("/resume/generate", json=resume_request.dict())
    print(f"   状态码: {response.status_code}")
    data = response.json()
    print(f"   文件路径: {data.get('file_path')}")
    print(f"   简历内容预览: {data['resume_content'][:100]}...")
    assert response.status_code == 200, "生成简历失败"
    print("   ✅ 简历生成成功")
    
    # 测试7: 列出简历
    print("\n📍 Test 7: 列出用户简历")
    response = client.get("/resume/list/api_test_user")
    data = response.json()
    print(f"   简历总数: {data['total']}")
    print(f"   简历文件: {data['resumes']}")
    assert response.status_code == 200, "列出简历失败"
    print("   ✅ 简历列表获取成功")
    
    # 测试8: 获取对话历史
    print("\n📍 Test 8: 获取对话历史")
    response = client.get("/history/api_test_user?limit=5")
    data = response.json()
    print(f"   历史记录数: {data['total']}")
    assert response.status_code == 200, "获取历史失败"
    print("   ✅ 对话历史获取成功")
    
    # 测试9: 执行工具
    print("\n📍 Test 9: 执行工具")
    from resume_agent.api.schemas import ToolExecutionRequest
    
    tool_request = ToolExecutionRequest(
        tool_name="search_keywords",
        parameters={"job_title": "数据工程师"}
    )
    response = client.post("/tool/execute", json=tool_request.dict())
    data = response.json()
    print(f"   执行状态: {'成功' if data['success'] else '失败'}")
    if data['success']:
        print(f"   关键词数量: {len(data.get('result', []))}")
    assert response.status_code == 200, "工具执行失败"
    print("   ✅ 工具执行成功")
    
    print("\n" + "="*60)
    print("✨ 所有API端点测试完成！")
    print("="*60)
    
    return True


if __name__ == "__main__":
    try:
        asyncio.run(test_api_endpoints())
        print("\n📚 API 已准备就绪！")
        print("\n启动API服务器的命令:")
        print("  python3 scripts/run_api.py")
        print("\n将在 http://localhost:8000 启动服务")
        print("API文档: http://localhost:8000/docs")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

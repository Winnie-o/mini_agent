#!/usr/bin/env python3
"""
简历导入工具 - 从 PDF/DOCX 文件导入简历信息
支持从已有的简历文件快速初始化系统
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from resume_agent import ResumeAgent
from resume_agent.tools.text_extractor import TextExtractor


def import_resume_from_file(file_path: str, user_id: str = "imported_user") -> bool:
    """
    从简历文件导入信息
    
    Args:
        file_path: 简历文件路径 (支持 PDF, DOCX, TXT)
        user_id: 用户 ID
        
    Returns:
        是否导入成功
    """
    
    print("\n" + "="*70)
    print("📤 简历导入工具")
    print("="*70 + "\n")
    
    # 检查文件是否存在
    file_path = Path(file_path)
    if not file_path.exists():
        print(f"❌ 错误: 文件不存在 - {file_path}")
        return False
    
    # 检查文件类型
    file_ext = file_path.suffix.lower()
    if file_ext not in ['.pdf', '.docx', '.txt']:
        print(f"❌ 错误: 不支持的文件类型 - {file_ext}")
        print("   支持的格式: PDF, DOCX, TXT")
        return False
    
    print(f"📄 文件: {file_path.name}")
    print(f"   类型: {file_ext.upper()}")
    print(f"   大小: {file_path.stat().st_size / 1024:.1f} KB\n")
    
    # 提取文本
    print("📖 正在提取文本...")
    try:
        text_content = TextExtractor.extract_from_file(str(file_path))
        
        if not text_content or not text_content.strip():
            print("❌ 错误: 无法从文件提取文本")
            return False
        
        print(f"✅ 成功提取文本 ({len(text_content)} 字符)\n")
    except Exception as e:
        print(f"❌ 提取失败: {e}\n")
        return False
    
    # 初始化 Agent
    print("🤖 初始化 Agent...")
    try:
        agent = ResumeAgent(user_id=user_id)
        print("✅ Agent 初始化成功\n")
    except Exception as e:
        print(f"❌ Agent 初始化失败: {e}\n")
        return False
    
    # 显示提取的内容预览
    print("📋 提取的内容预览:")
    print("-" * 70)
    preview = text_content[:500].replace('\n', '\n   ')
    print(f"   {preview}")
    if len(text_content) > 500:
        print(f"   ... (还有 {len(text_content) - 500} 字符)")
    print("-" * 70 + "\n")
    
    # 询问是否自动解析
    print("💡 提示: 系统可以尝试自动解析简历内容")
    print("   - 手动编辑: 将原始文本作为职业总结保存")
    print("   - 智能解析: 尝试提取姓名、邮箱、工作经验等信息\n")
    
    choice = input("是否进行智能解析? (y/n，默认 n): ").strip().lower()
    
    if choice == 'y':
        # 尝试进行 AI 解析（如果有 LLM）
        print("\n🤖 使用 AI 进行智能解析...")
        
        if agent.llm is None:
            print("⚠️  LLM 未初始化，将使用基础解析\n")
            resume_data = parse_resume_basic(text_content)
        else:
            print("✅ LLM 已初始化，使用 AI 解析\n")
            resume_data = parse_resume_with_ai(text_content, agent)
    else:
        print("\n📝 使用基础解析...")
        resume_data = parse_resume_basic(text_content)
    
    # 显示解析结果
    print("📊 解析结果:")
    print("-" * 70)
    if resume_data.get('name'):
        print(f"   姓名: {resume_data['name']}")
    if resume_data.get('email'):
        print(f"   邮箱: {resume_data['email']}")
    if resume_data.get('phone'):
        print(f"   电话: {resume_data['phone']}")
    if resume_data.get('location'):
        print(f"   城市: {resume_data['location']}")
    if resume_data.get('job_target'):
        print(f"   职位: {resume_data['job_target']}")
    if resume_data.get('experiences'):
        print(f"   工作经验: {len(resume_data['experiences'])} 条")
    if resume_data.get('skills'):
        print(f"   技能: {', '.join(resume_data['skills'][:5])}")
        if len(resume_data['skills']) > 5:
            print(f"         ... 等 {len(resume_data['skills']) - 5} 项")
    print("-" * 70 + "\n")
    
    # 确认保存
    confirm = input("是否保存这些信息? (y/n，默认 y): ").strip().lower()
    if confirm == 'n':
        print("❌ 已取消保存\n")
        return False
    
    # 保存数据
    print("💾 正在保存数据...")
    try:
        agent.save_user_info(resume_data)
        print("✅ 数据已保存\n")
    except Exception as e:
        print(f"❌ 保存失败: {e}\n")
        return False
    
    # 显示后续选项
    print("="*70)
    print("✅ 导入完成！\n")
    print("📌 后续步骤:")
    print("   1. 运行交互式工具查看和编辑:")
    print("      python3 run_interactive.py")
    print("   2. 生成 HTML 和 PDF:")
    print("      python3 run_interactive.py")
    print("      选择选项 4 (生成 HTML) 和 5 (生成 PDF)")
    print("   3. 用 AI 优化职业总结:")
    print("      export DEEPSEEK_API_KEY='sk-...'")
    print("      python3 run_interactive.py")
    print("      选择选项 2 (AI 生成)\n")
    
    return True


def parse_resume_basic(text: str) -> Dict[str, Any]:
    """基础简历解析"""
    
    resume_data = {
        'summary': text[:500],  # 使用文本的前 500 字作为职业总结
        'experiences': [],
        'skills': [],
        'name': '',
        'email': '',
        'phone': '',
        'location': '',
        'job_target': '待定'
    }
    
    # 尝试提取常见信息
    lines = text.split('\n')
    
    # 查找邮箱
    for line in lines:
        if '@' in line and '.' in line:
            email = line.split()[0] if ' ' in line else line
            if '@' in email and email.count('@') == 1:
                resume_data['email'] = email.strip()
                break
    
    # 查找电话
    for line in lines:
        # 匹配中国手机号或电话号码
        import re
        phone_match = re.search(r'1[3-9]\d{9}|0\d{2,3}-?\d{7,8}', line)
        if phone_match:
            resume_data['phone'] = phone_match.group()
            break
    
    # 使用第一行作为名字（通常是名字）
    if lines:
        first_line = lines[0].strip()
        if len(first_line) < 20 and not first_line.endswith('.'):
            resume_data['name'] = first_line
    
    return resume_data


def parse_resume_with_ai(text: str, agent: 'ResumeAgent') -> Dict[str, Any]:
    """
    使用 AI 进行智能简历解析
    注: 这是一个占位符实现，实际使用时需要调用 LLM
    """
    
    # 目前仍使用基础解析
    # 在实现 LLM 完整功能后，这里可以调用 AI 进行更智能的解析
    return parse_resume_basic(text)


def main():
    """主函数"""
    
    print("\n" + "="*70)
    print("🚀 Resume Agent - 简历导入工具")
    print("="*70)
    print("\n使用方法:")
    print("  python3 import_resume.py <简历文件路径> [用户ID]\n")
    print("示例:")
    print("  python3 import_resume.py /path/to/resume.pdf")
    print("  python3 import_resume.py ~/Documents/my_resume.docx my_user_id\n")
    
    # 获取命令行参数
    if len(sys.argv) < 2:
        # 交互式选择文件
        print("📂 请输入简历文件路径:")
        file_path = input("文件路径: ").strip()
        
        if not file_path:
            print("❌ 未提供文件路径")
            return 1
        
        user_id = input("\n用户ID (默认 'imported_user'): ").strip()
        if not user_id:
            user_id = "imported_user"
    else:
        file_path = sys.argv[1]
        user_id = sys.argv[2] if len(sys.argv) > 2 else "imported_user"
    
    # 执行导入
    success = import_resume_from_file(file_path, user_id)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

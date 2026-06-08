#!/usr/bin/env python3
"""
对话式 AI Agent - 交互式命令行界面
基于 LLM 驱动的自由对话 Agent，支持：
  - 问心情 + 提供工作选项
  - 制作简历（自主对话收集信息/上传文件 → LLM STAR 原则重写 → HTML+PDF）
"""

import asyncio
import os
import sys
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

# 加载 .env 文件
from dotenv import load_dotenv
load_dotenv(encoding='utf-8')

# 项目导入 (确保这些模块在你本地是存在的)
from resume_agent import ResumeAgent
from resume_agent.llm import LLMConfig, LLMProvider
from resume_agent.core.prompts import SystemPrompts


class ConversationalAgent:
    """对话式 AI Agent - LLM 驱动的自由对话工作流"""
    
    def __init__(self):
        self.user_id = f"user_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.agent: Optional[ResumeAgent] = None
        self.llm_ready = False
        
        self.dialog_history: List[Dict[str, str]] = []  # 完整对话历史
        self.current_mode = "chat"  # "chat" | "resume"
        self.action_detected = False
        self.current_action = None
        
        # 存储上传的文件内容
        self.uploaded_file_content: Optional[str] = None
        self.uploaded_filename: Optional[str] = None
        
    # ============================================================
    # 初始化
    # ============================================================
    
    def check_api_key(self) -> bool:
        """检查 DeepSeek API Key"""
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            self._print_header("⚠️  缺少 API Key")
            print("需要 DeepSeek API Key 才能启动 AI 对话。")
            print("\n设置方法:")
            print("  export DEEPSEEK_API_KEY='sk-...'")
            print("\n获取 API Key: https://platform.deepseek.com/api_keys")
            return False
        return True
    
    async def init_agent(self):
        """初始化 Agent（含 LLM）"""
        self._print_header("🚀 初始化 AI 助手")
        
        if not self.check_api_key():
            return False
        
        self._print_step("正在配置 DeepSeek LLM...")
        
        try:
            config = LLMConfig(provider=LLMProvider.DEEPSEEK)
            self.agent = ResumeAgent(user_id=self.user_id, llm_config=config)
            self.llm_ready = self.agent.llm is not None
            
            if self.llm_ready:
                print("  ✅ 初始化成功！\n")
                return True
            else:
                print("  ❌ LLM 初始化失败，请检查 API Key 是否正确\n")
                return False
                
        except Exception as e:
            print(f"  ❌ 初始化失败: {e}\n")
            return False
    
    # ============================================================
    # 打印辅助
    # ============================================================
    
    def _print_header(self, text: str):
        print(f"\n{'='*60}")
        print(f"  {text}")
        print(f"{'='*60}\n")
    
    def _print_step(self, text: str):
        print(f"  {text}")
    
    def _print_separator(self):
        print(f"\n{'─'*60}\n")
    
    # ============================================================
    # LLM 闲聊模式调用与清理 (防止幻觉 & 清理终端)
    # ============================================================
    
    def _build_system_prompt(self) -> str:
        """构建闲聊对话的 System Prompt，动态注入上传的文件内容以消除幻觉"""
        base_prompt = SystemPrompts.get_conversational_prompt()
        
        if self.uploaded_file_content:
            file_context = (
                f"\n\n=========================================\n"
                f"【极其重要：这是用户刚刚上传的真实简历内容】\n"
                f"文件名：{self.uploaded_filename}\n"
                f"内容提取：\n{self.uploaded_file_content}\n"
                f"=========================================\n"
                f"请你务必仔细阅读上述真实的简历内容。\n"
                f"接下来的对话，你必须严格基于上面的真实数据与用户沟通。绝对禁止编造虚假的姓名、学校或工作经历！如果信息不全，请向用户提问补充。"
            )
            return base_prompt + file_context
            
        return base_prompt
    
    async def _call_llm(self) -> str:
        """调用 LLM 获取闲聊回复"""
        system_prompt = self._build_system_prompt()
        
        messages = [{"role": msg["role"], "content": msg["content"]} for msg in self.dialog_history]
        if not messages:
            messages = [{"role": "user", "content": "你好！"}]
        
        response = await self.agent.llm.chat(
            messages=messages,
            system_prompt=system_prompt
        )
        return response
    
    def _detect_action(self, text: str) -> Optional[str]:
        """检测 LLM 回复中的 Action 标记"""
        match = re.search(r'\[ACTION:(\w+)\]', text)
        if match:
            return match.group(1)
        return None
    
    def _clean_llm_reply(self, text: str) -> str:
        """清理 LLM 的回复，移除 Action 标记和推理模型的思考过程"""
        text = re.sub(r'\s*\[ACTION:\w+\]\s*', '', text).strip()
        text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
        text = re.sub(r'\[思考过程\].*?\[回答\]\s*', '', text, flags=re.DOTALL).strip()
        return text
    
    # ============================================================
    # 文件上传处理
    # ============================================================
    
    def _ask_file_upload(self) -> bool:
        """询问用户是否要上传文件"""
        print("\n📂 请输入您的简历文件路径（直接按 Enter 跳过）：")
        file_path = input("📎 文件路径: ").strip()
        
        if not file_path:
            return False
            
        return self._try_extract_file(file_path)
        
    def _looks_like_file_path(self, text: str) -> bool:
        """检测输入是否像一个文件路径"""
        text = text.strip()
        has_ext = any(text.endswith(ext) for ext in ['.pdf', '.docx', '.txt', '.PDF', '.DOCX', '.TXT'])
        has_path = '/' in text or '\\' in text or text.startswith('~')
        return has_ext or has_path
    
    def _try_extract_file(self, file_path: str) -> bool:
        """尝试使用工具提取文件内容"""
        file_path = os.path.expanduser(file_path.strip())
        file_path = os.path.abspath(file_path)
        
        if not os.path.exists(file_path):
            print(f"  ❌ 文件不存在: {file_path}")
            return False
        
        ext = Path(file_path).suffix.lower()
        if ext not in ['.pdf', '.docx', '.txt']:
            print(f"  ❌ 不支持的文件格式: {ext}，请使用 PDF/DOCX/TXT")
            return False
        
        self._print_step(f"正在提取文件内容: {os.path.basename(file_path)}...")
        try:
            extracted_text = self.agent.execute_tool("extract_from_file", file_path=file_path)
            
            if extracted_text and extracted_text.strip():
                self.uploaded_file_content = extracted_text
                self.uploaded_filename = os.path.basename(file_path)
                print(f"  ✅ 文件提取成功（共 {len(extracted_text)} 字符），已保存在记忆中。")
                return True
            else:
                print("  ⚠️  提取的内容为空。")
                return False
        except Exception as e:
            print(f"  ❌ 文件提取失败: {e}")
            return False

    # ============================================================
    # 核心：生成 HTML 简历 (包含超长代码接力续写机制)
    # ============================================================

    def _extract_html_from_text(self, text: str) -> Optional[str]:
        """从 LLM 回复中精准提取 HTML 代码，容忍大模型因 Token 限制导致的截断"""
        if not text:
            return None
            
        html_content = None
        
        # 策略1：尝试匹配 markdown 代码块
        match = re.search(r'```(?:html)?\s*(<[!a-zA-Z].*?)(?:```|$)', text, re.IGNORECASE | re.DOTALL)
        if match:
            html_content = match.group(1).strip()
        else:
            # 策略2：直接寻找 HTML 特征开头
            start_idx = text.find("<!DOCTYPE html>")
            if start_idx == -1:
                start_idx = text.lower().find("<html")
            
            if start_idx != -1:
                end_idx = text.lower().rfind("</html>")
                if end_idx != -1:
                    html_content = text[start_idx:end_idx + 7]
                else:
                    # 被截断了，直接拿到底
                    html_content = text[start_idx:]
        
        if not html_content:
            return None
            
        # 终极防崩溃：即使续写了多次还是没写完，强制闭合标签以保证基本预览
        html_content_lower = html_content.lower()
        if "</html>" not in html_content_lower:
            print("  ⚠️ 警告: 经历多次续写代码仍不完整，正在尝试自动修复闭合标签...")
            if "<script" in html_content_lower and "</script>" not in html_content_lower[html_content_lower.rfind("<script"):]:
                 html_content += "\n    </script>"
            if "</body>" not in html_content_lower:
                html_content += "\n</body>\n</html>"
            else:
                html_content += "\n</html>"
                
        return html_content

    async def _generate_resume(self):
        """严格按照 SystemPrompts 执行端到端的 HTML 简历生成"""
        self._print_header("📄 正在分析信息并生成专业 HTML 简历")
        self.current_mode = "resume"
        
        if not self.agent or not self.agent.llm:
            print("  ❌ LLM 未初始化，无法生成")
            return

        self._print_step("正在梳理用户上传的底稿与对话需求...")
        
        cv_content = self.uploaded_file_content if self.uploaded_file_content else "用户未上传初始简历文件，请根据下方 query 中的对话记录提取信息。"
        
        query_lines = []
        for msg in self.dialog_history:
            role_name = "用户" if msg["role"] == "user" else "AI助手"
            query_lines.append(f"{role_name}: {msg['content']}")
        query_content = "\n".join(query_lines) if query_lines else "帮我制作一份专业的简历。"

        system_prompt = SystemPrompts.get_system_prompt()
        
        user_prompt = f"""请严格按照 System Prompt 中的核心工作流程，帮我制作简历。

【输入变量 {{cv}}：用户原始简历/背景资料】
{cv_content}

【输入变量 {{query}}：用户对话记录与特定需求】
{query_content}

任务要求：
1. 深度分析 {{cv}} 和 {{query}} 中的信息。
2. 遇到工作/实习、项目经历，请严格应用 STAR 原则重写。
3. 将最终内容精确替换到你 System Prompt 中的【基础 HTML 模板】内。
4. 如果缺少某项信息，请保留模板原本的占位代码，绝不可删除任何 DOM 节点！
5. 将最终的完整 HTML 代码包裹在 ```html 标签中输出。不要使用"省略"等词眼，如果太长没写完也没关系。
"""

        self._print_step("AI 正在渲染 HTML 模板...")
        self._print_step("⏳ 由于排版代码极长，可能需要 1-3 分钟。若触发字数截断系统将自动发起续写接力，请耐心等待...")
        
        html_content = None
        llm_response = ""
        messages = [{"role": "user", "content": user_prompt}]
        
        try:
            # 第一次生成调用
            response_chunk = await self.agent.llm.chat(
                messages=messages,
                system_prompt=system_prompt,
                extra_body={"temperature": 0.1, "max_tokens": 8000}
            )
            llm_response = response_chunk
            
            # ==========================================
            # 核心机制：死循环检测与自动拼接续写
            # ==========================================
            retries = 0
            max_retries = 3  # 最多允许续写 3 次
            
            while "</html>" not in llm_response.lower() and retries < max_retries:
                print(f"  ⚡ 检测到大模型输出达到单次字数上限，正在触发第 {retries + 1} 次自动接力续写...")
                
                # 将刚才未写完的内容塞入历史
                messages.append({"role": "assistant", "content": response_chunk})
                # 命令模型接力
                messages.append({
                    "role": "user", 
                    "content": "你的 HTML 代码输出被截断了。请**直接从刚才断掉的字符处继续往下写**，绝对不要重复输出前面已经写过的代码！不要有任何废话解释，直接输出剩下的代码，直到输出 </html> 为止。"
                })
                
                # 发起续写请求
                response_chunk = await self.agent.llm.chat(
                    messages=messages,
                    system_prompt=system_prompt,
                    extra_body={"temperature": 0.1, "max_tokens": 8000}
                )
                
                # 清除续写片段开头和结尾可能附带的 markdown 标记
                clean_chunk = re.sub(r'^```(?:html)?\s*\n?', '', response_chunk, flags=re.IGNORECASE)
                clean_chunk = re.sub(r'```\s*$', '', clean_chunk).strip()
                
                # 无缝拼接到总结果中
                llm_response += "\n" + clean_chunk
                retries += 1
            
            if "</html>" not in llm_response.lower():
                print("  ⚠️ 警告: 续写 3 次后仍未见结束标签，强行提取现有部分。")
                
            html_content = self._extract_html_from_text(llm_response)
            
            if html_content:
                print("  ✅ AI 成功生成排版的 HTML 简历代码")
            else:
                print("  ⚠️ AI 回复中未能解析出 HTML 结构。")
                
        except Exception as e:
            print(f"  ❌ AI 生成 HTML 失败: {e}")
            return

        # 无论成功与否，保留一个 debug 副本
        if llm_response:
            debug_file = f"debug_response_{self.user_id}.txt"
            with open(debug_file, "w", encoding="utf-8") as f:
                f.write(llm_response)

        # 保存及预览流程
        if html_content:
            html_filename = f"resume_{self.user_id}.html"
            with open(html_filename, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"  ✅ HTML 已保存至: {os.path.abspath(html_filename)}")
            
            import webbrowser
            try:
                webbrowser.open(f"file://{os.path.abspath(html_filename)}")
                print("  🌐 已自动在浏览器中打开简历预览")
            except Exception:
                pass
            
            print("\n  🔄 正在尝试转换为 PDF...")
            try:
                if hasattr(self.agent, 'html_handler') and hasattr(self.agent.html_handler, 'html_to_pdf'):
                    pdf_path = self.agent.html_handler.html_to_pdf(html_content)
                    
                    if pdf_path and os.path.exists(pdf_path):
                        print(f"  ✅ PDF 已保存: {pdf_path}")
                        import subprocess
                        import platform
                        if platform.system() == 'Darwin':
                            subprocess.run(['open', pdf_path])
                        elif platform.system() == 'Windows':
                            os.startfile(pdf_path)
                        else:
                            subprocess.run(['xdg-open', pdf_path])
                    else:
                        print("  ⚠️  PDF 生成可能不完整，请使用 HTML 版本在浏览器中打印 (Ctrl+P)")
            except Exception as e:
                print(f"  ⚠️  PDF 转换失败: {e}，请直接在浏览器中打开 HTML 打印为 PDF。")
        else:
            print(f"  📝 已将 AI 原始回复保存至 {debug_file} 以供排查问题")

    # ============================================================
    # 主对话循环
    # ============================================================
    
    async def run(self):
        """主对话循环"""
        self._print_header("🤖 欢迎使用 AI 助手「小智」")
        
        success = await self.init_agent()
        if not success:
            return
        
        print("输入 'quit' 或 'exit' 退出对话\n")
        
        self._print_separator()
        self._print_step("AI 正在思考...")
        
        welcome = await self._call_llm()
        clean_welcome = self._clean_llm_reply(welcome)
        self.dialog_history.append({"role": "assistant", "content": clean_welcome})
        
        print(f"\n🤖 小智：{clean_welcome}\n")
        
        while True:
            # 检测上一次回复中是否有动作标记
            action = self._detect_action(welcome)
            if action:
                self.action_detected = True
                self.current_action = action
                
                if action == "generate_resume":
                    print("  🔔 检测到完成收集，开始制作简历...")
                    self._print_separator()
                    await self._generate_resume()
                    self._print_completion()
                    return
                elif action in ("upload_file", "ask_file"):
                    has_file = self._ask_file_upload()
                    if has_file:
                        file_msg = f"用户上传了简历文件：{self.uploaded_filename}"
                        self.dialog_history.append({"role": "user", "content": file_msg})
                    else:
                        self.dialog_history.append({"role": "user", "content": "用户选择不上传文件，直接通过对话沟通"})
                    
                    self._print_separator()
                    self._print_step("AI 正在深度阅读文件...")
                    welcome = await self._call_llm()
                    clean = self._clean_llm_reply(welcome)
                    self.dialog_history.append({"role": "assistant", "content": clean})
                    print(f"\n🤖 小智：{clean}\n")
                    continue
            
            # 用户输入阶段
            user_input = input("✏️  请输入: ").strip()
            
            if user_input.lower() in ('quit', 'exit', 'q'):
                print("\n👋 再见！")
                break
            
            if not user_input:
                continue
            
            # 路径检测与尝试提取
            if self._looks_like_file_path(user_input):
                file_ok = self._try_extract_file(user_input)
                if file_ok:
                    file_msg = f"用户上传了简历文件：{self.uploaded_filename}"
                else:
                    file_msg = f"用户输入: {user_input}"
                self.dialog_history.append({"role": "user", "content": file_msg})
            else:
                self.dialog_history.append({"role": "user", "content": user_input})
            
            # AI 响应阶段
            self._print_separator()
            self._print_step("AI 正在思考...")
            
            try:
                response = await self._call_llm()
            except Exception as e:
                print(f"\n❌ LLM 调用出错: {e}")
                continue
            
            action = self._detect_action(response)
            clean_response = self._clean_llm_reply(response)
            
            # 保存到对话历史
            self.dialog_history.append({"role": "assistant", "content": clean_response})
            print(f"\n🤖 小智：{clean_response}\n")
            
            # 更新 welcome 以供下次循环的动作判定
            welcome = response
            
            if action:
                self.action_detected = True
                self.current_action = action
                
                if action == "generate_resume":
                    print("  🔔 检测到完成收集，开始制作简历...")
                    self._print_separator()
                    await self._generate_resume()
                    self._print_completion()
                    return
                elif action in ("upload_file", "ask_file"):
                    has_file = self._ask_file_upload()
                    if has_file:
                        file_msg = f"用户上传了简历文件：{self.uploaded_filename}"
                    else:
                        file_msg = "用户选择不上传文件，直接通过对话沟通"
                    self.dialog_history.append({"role": "user", "content": file_msg})
                    
                    self._print_separator()
                    self._print_step("AI 正在深度阅读文件...")
                    welcome = await self._call_llm()
                    clean2 = self._clean_llm_reply(welcome)
                    self.dialog_history.append({"role": "assistant", "content": clean2})
                    print(f"\n🤖 小智：{clean2}\n")
    
    def _print_completion(self):
        """打印完成信息"""
        print("\n" + "="*60)
        print("  🎉 简历生成全部完成！")
        print("="*60)
        print("\n感谢使用！👋")


async def main():
    """主入口"""
    try:
        app = ConversationalAgent()
        await app.run()
    except KeyboardInterrupt:
        print("\n\n👋 程序已中断")
    except Exception as e:
        print(f"\n❌ 出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())

"""代码执行工具 - 安全地执行数据处理和格式转换"""

from typing import Any, Optional
import json


class CodeExecutionTool:
    """代码执行工具 - 用于数据处理、格式转换等操作"""
    
    # 允许的安全函数和模块
    SAFE_BUILTINS = {
        'len', 'str', 'int', 'float', 'list', 'dict', 'tuple', 'set',
        'sorted', 'reversed', 'enumerate', 'zip', 'map', 'filter',
        'sum', 'min', 'max', 'abs', 'round', 'range', 'print',
        'isinstance', 'type', 'bool', 'all', 'any', 'format'
    }
    
    def __init__(self):
        """初始化代码执行工具"""
        pass
    
    def execute_json_transform(self, data: dict, transform_code: str) -> Optional[dict]:
        """执行JSON数据转换
        
        Args:
            data: 输入数据
            transform_code: Python代码片段，操作变量 'data'
            
        Returns:
            转换后的数据或None
        """
        try:
            # 创建安全的执行环境
            safe_dict = {
                '__builtins__': {k: __builtins__[k] for k in self.SAFE_BUILTINS if k in __builtins__},
                'data': data,
                'json': json
            }
            
            # 执行代码
            exec(transform_code, safe_dict)
            
            # 返回转换后的data
            return safe_dict.get('data', data)
        except Exception as e:
            print(f"代码执行错误: {e}")
            return None
    
    def execute_text_processing(self, text: str, code: str) -> Optional[str]:
        """执行文本处理
        
        Args:
            text: 输入文本
            code: 处理代码，操作变量 'text'
            
        Returns:
            处理后的文本或None
        """
        try:
            safe_dict = {
                '__builtins__': {k: __builtins__[k] for k in self.SAFE_BUILTINS if k in __builtins__},
                'text': text
            }
            
            exec(code, safe_dict)
            return safe_dict.get('text', text)
        except Exception as e:
            print(f"文本处理错误: {e}")
            return None
    
    def markdown_to_json(self, markdown_content: str) -> Optional[dict]:
        """将Markdown格式的简历转换为JSON
        
        Args:
            markdown_content: Markdown内容
            
        Returns:
            JSON格式的数据或None
        """
        try:
            # 简化的Markdown解析逻辑
            resume_data = {
                "personal_info": {},
                "experience": [],
                "education": [],
                "skills": [],
                "projects": []
            }
            
            lines = markdown_content.split('\n')
            current_section = None
            current_item = {}
            
            for line in lines:
                line = line.strip()
                
                if line.startswith('## '):
                    section = line[3:].lower()
                    if section in resume_data:
                        current_section = section
                elif line and current_section:
                    if line.startswith('-') or line.startswith('*'):
                        resume_data[current_section].append(line[1:].strip())
                    elif ':' in line:
                        key, value = line.split(':', 1)
                        current_item[key.strip()] = value.strip()
            
            return resume_data
        except Exception as e:
            print(f"Markdown转换错误: {e}")
            return None
    
    def json_to_markdown(self, data: dict) -> Optional[str]:
        """将JSON格式的简历转换为Markdown
        
        Args:
            data: JSON格式的简历数据
            
        Returns:
            Markdown格式的内容或None
        """
        try:
            md_lines = []
            
            # 个人信息
            if data.get('personal_info'):
                md_lines.append("# 个人信息\n")
                for key, value in data['personal_info'].items():
                    md_lines.append(f"- **{key}**: {value}")
                md_lines.append("")
            
            # 工作经历
            if data.get('experience'):
                md_lines.append("## 工作经历\n")
                for exp in data['experience']:
                    md_lines.append(f"### {exp.get('position', '')}")
                    md_lines.append(f"- 公司: {exp.get('company', '')}")
                    md_lines.append(f"- 时间: {exp.get('duration', '')}")
                    md_lines.append(f"- 描述: {exp.get('description', '')}\n")
            
            # 教育背景
            if data.get('education'):
                md_lines.append("## 教育背景\n")
                for edu in data['education']:
                    md_lines.append(f"- {edu}\n")
            
            # 技能
            if data.get('skills'):
                md_lines.append("## 技能\n")
                for skill in data['skills']:
                    md_lines.append(f"- {skill}")
                md_lines.append("")
            
            # 项目
            if data.get('projects'):
                md_lines.append("## 项目\n")
                for project in data['projects']:
                    md_lines.append(f"- {project}\n")
            
            return '\n'.join(md_lines)
        except Exception as e:
            print(f"JSON转换错误: {e}")
            return None

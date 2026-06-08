"""文本提取工具 - 从各种文件格式提取文本"""

from pathlib import Path
from typing import Optional
import PyPDF2

try:
    from docx import Document
except ImportError:
    Document = None


class TextExtractor:
    """文本提取工具 - 支持 PDF、DOCX、TXT 等格式"""
    
    # 支持的文件格式
    SUPPORTED_FORMATS = ['.pdf', '.docx', '.txt', '.doc']
    
    @staticmethod
    def extract_from_file(file_path: str) -> Optional[str]:
        """从文件中提取文本
        
        Args:
            file_path: 文件路径
            
        Returns:
            提取的文本或 None
        """
        try:
            path = Path(file_path)
            
            # 检查文件是否存在
            if not path.exists():
                print(f"文件不存在: {file_path}")
                return None
            
            # 检查文件格式
            suffix = path.suffix.lower()
            
            if suffix == '.pdf':
                return TextExtractor.extract_from_pdf(file_path)
            elif suffix == '.docx':
                return TextExtractor.extract_from_docx(file_path)
            elif suffix == '.txt':
                return TextExtractor.extract_from_txt(file_path)
            else:
                print(f"不支持的文件格式: {suffix}")
                return None
        except Exception as e:
            print(f"文本提取错误: {e}")
            return None
    
    @staticmethod
    def extract_from_pdf(pdf_path: str) -> Optional[str]:
        """从 PDF 文件中提取文本
        
        Args:
            pdf_path: PDF 文件路径
            
        Returns:
            提取的文本或 None
        """
        try:
            text = []
            with open(pdf_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)
                
                # 遍历所有页面
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    if page_text:
                        text.append(page_text)
            
            result = '\n'.join(text)
            print(f"✅ PDF 文本提取成功 ({len(result)} 字符)")
            return result
        except Exception as e:
            print(f"PDF 文本提取错误: {e}")
            return None
    
    @staticmethod
    def extract_from_docx(docx_path: str) -> Optional[str]:
        """从 DOCX 文件中提取文本
        
        Args:
            docx_path: DOCX 文件路径
            
        Returns:
            提取的文本或 None
        """
        if Document is None:
            print("❌ python-docx 未安装")
            return None
        
        try:
            doc = Document(docx_path)
            text = []
            
            # 提取段落文本
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text.append(paragraph.text)
            
            # 提取表格文本
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        row_text.append(cell.text)
                    text.append(' | '.join(row_text))
            
            result = '\n'.join(text)
            print(f"✅ DOCX 文本提取成功 ({len(result)} 字符)")
            return result
        except Exception as e:
            print(f"DOCX 文本提取错误: {e}")
            return None
    
    @staticmethod
    def extract_from_txt(txt_path: str) -> Optional[str]:
        """从 TXT 文件中提取文本
        
        Args:
            txt_path: TXT 文件路径
            
        Returns:
            文件内容或 None
        """
        try:
            with open(txt_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            print(f"✅ TXT 文本提取成功 ({len(text)} 字符)")
            return text
        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(txt_path, 'r', encoding='gbk') as f:
                    text = f.read()
                print(f"✅ TXT 文本提取成功 (GBK 编码, {len(text)} 字符)")
                return text
            except Exception as e:
                print(f"TXT 文本提取错误: {e}")
                return None
        except Exception as e:
            print(f"TXT 文本提取错误: {e}")
            return None
    
    @staticmethod
    def parse_resume_sections(text: str) -> dict:
        """解析简历文本，提取主要信息维度
        
        尝试识别以下部分：
        - 姓名 / 联系方式
        - 工作经历
        - 教育背景
        - 技能
        - 项目经历
        
        Args:
            text: 简历文本
            
        Returns:
            包含各个部分的字典
        """
        import re
        
        sections = {
            'personal_info': '',
            'education': '',
            'experience': '',
            'projects': '',
            'skills': '',
            'other': ''
        }
        
        # 分割逻辑：查找常见的标题关键词
        lines = text.split('\n')
        current_section = 'personal_info'
        current_content = []
        
        section_keywords = {
            'education': ['教育背景', '教育', '学历', '学校'],
            'experience': ['工作经历', '工作经验', '职业经历', '就职'],
            'projects': ['项目经历', '项目经验', '项目', '个人项目'],
            'skills': ['技能', '专业技能', '技术栈', '核心技能'],
            'other': ['其他', '证书', '语言', '荣誉']
        }
        
        for line in lines:
            line_lower = line.lower()
            
            # 检查是否是新的部分标题
            found_section = False
            for section, keywords in section_keywords.items():
                if any(kw in line_lower for kw in keywords):
                    # 保存当前部分
                    if current_content:
                        sections[current_section] = '\n'.join(current_content)
                    
                    current_section = section
                    current_content = []
                    found_section = True
                    break
            
            if not found_section and line.strip():
                current_content.append(line)
        
        # 保存最后的部分
        if current_content:
            sections[current_section] = '\n'.join(current_content)
        
        return sections

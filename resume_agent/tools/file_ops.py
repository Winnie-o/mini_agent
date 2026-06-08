"""文件操作工具 - 读写、创建和导出简历文件"""

from pathlib import Path
from typing import Optional, Union
from ..config import settings


class FileOperationsTool:
    """文件操作工具 - 管理简历文件的创建、读取和导出"""
    
    def __init__(self):
        """初始化文件操作工具"""
        self.resume_dir = settings.resume_output_dir
        self.resume_dir.mkdir(parents=True, exist_ok=True)
    
    def read_file(self, file_path: Union[str, Path]) -> Optional[str]:
        """读取文件内容
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件内容或None
        """
        try:
            path = Path(file_path)
            if not path.exists():
                print(f"文件不存在: {file_path}")
                return None
            
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"读取文件错误: {e}")
            return None
    
    def write_file(self, file_path: Union[str, Path], content: str) -> bool:
        """写入文件内容
        
        Args:
            file_path: 文件路径
            content: 文件内容
            
        Returns:
            是否成功
        """
        try:
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"文件已保存: {file_path}")
            return True
        except Exception as e:
            print(f"写入文件错误: {e}")
            return False
    
    def save_resume_markdown(self, user_id: str, content: str, filename: Optional[str] = None) -> str:
        """保存Markdown格式的简历
        
        Args:
            user_id: 用户ID
            content: 简历内容
            filename: 文件名（默认为 resume_[timestamp].md）
            
        Returns:
            保存的文件路径
        """
        if not filename:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"resume_{user_id}_{timestamp}.md"
        
        file_path = self.resume_dir / filename
        self.write_file(file_path, content)
        return str(file_path)
    
    def save_resume_json(self, user_id: str, data: dict, filename: Optional[str] = None) -> str:
        """保存JSON格式的简历数据
        
        Args:
            user_id: 用户ID
            data: 简历数据字典
            filename: 文件名
            
        Returns:
            保存的文件路径
        """
        import json
        from datetime import datetime
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"resume_{user_id}_{timestamp}.json"
        
        file_path = self.resume_dir / filename
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"简历已保存: {file_path}")
        return str(file_path)
    
    def list_user_resumes(self, user_id: str) -> list:
        """列出用户的所有简历文件
        
        Args:
            user_id: 用户ID
            
        Returns:
            文件列表
        """
        files = list(self.resume_dir.glob(f"resume_{user_id}_*"))
        return [f.name for f in files]
    
    def delete_file(self, file_path: Union[str, Path]) -> bool:
        """删除文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否成功
        """
        try:
            path = Path(file_path)
            if path.exists():
                path.unlink()
                print(f"文件已删除: {file_path}")
                return True
            return False
        except Exception as e:
            print(f"删除文件错误: {e}")
            return False
    
    def save_resume_html(self, user_id: str, html_content: str, filename: Optional[str] = None) -> str:
        """保存HTML格式的简历
        
        Args:
            user_id: 用户ID
            html_content: HTML内容
            filename: 文件名（默认为 resume_[timestamp].html）
            
        Returns:
            保存的文件路径
        """
        if not filename:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"resume_{user_id}_{timestamp}.html"
        
        file_path = self.resume_dir / filename
        self.write_file(file_path, html_content)
        return str(file_path)
    
    def extract_pdf_text(self, pdf_path: str) -> Optional[str]:
        """从PDF中提取文本
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            提取的文本或None
        """
        try:
            import PyPDF2
            
            with open(pdf_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)
                text = []
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    if page_text:
                        text.append(page_text)
            
            result = '\n'.join(text)
            print(f"✅ PDF文本提取成功 ({len(result)} 字符)")
            return result
        except Exception as e:
            print(f"PDF文本提取错误: {e}")
            return None
    
    def extract_docx_text(self, docx_path: str) -> Optional[str]:
        """从DOCX中提取文本
        
        Args:
            docx_path: DOCX文件路径
            
        Returns:
            提取的文本或None
        """
        try:
            from docx import Document
            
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
            print(f"✅ DOCX文本提取成功 ({len(result)} 字符)")
            return result
        except Exception as e:
            print(f"DOCX文本提取错误: {e}")
            return None

"""应用配置管理"""

from pydantic_settings import BaseSettings
from pathlib import Path
from typing import Optional


class Settings(BaseSettings):
    """应用配置类"""
    
    # LLM配置
    openai_api_key: str = ""
    deepseek_api_key: str = ""
    llm_model: str = "gpt-4"
    
    # 路径配置
    base_dir: Path = Path(__file__).parent.parent
    data_dir: Path = base_dir / "data"
    user_data_dir: Path = data_dir / "users"
    resume_output_dir: Path = data_dir / "resumes"
    prompts_dir: Path = base_dir / "prompts"
    
    # Web搜索配置
    google_search_api_key: Optional[str] = None
    google_search_engine_id: Optional[str] = None
    
    # API配置
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = False
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
    
    def __init__(self, **data):
        super().__init__(**data)
        # 确保目录存在
        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        self.resume_output_dir.mkdir(parents=True, exist_ok=True)
        self.prompts_dir.mkdir(parents=True, exist_ok=True)


# 全局配置实例
settings = Settings()

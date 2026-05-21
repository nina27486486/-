"""
系统配置管理模块
"""
from typing import List, Optional, Union
from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )
    
    # 应用基础配置
    APP_NAME: str = "Expense Audit Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, description="调试模式")
    ENVIRONMENT: str = Field(default="development", description="运行环境")
    
    # API配置
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "财务报销单智能审核系统"
    
    # 安全配置
    SECRET_KEY: str = Field(default="your-secret-key-change-in-production", description="JWT密钥")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7天
    ALGORITHM: str = "HS256"
    
    # CORS配置
    BACKEND_CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173", "http://localhost:8080", "http://127.0.0.1:3000", "*"],
        description="允许的跨域来源"
    )
    
    # 数据库配置 (支持 PostgreSQL 和 SQLite)
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./expense_audit.db",
        description="数据库连接字符串 (postgresql+asyncpg://... 或 sqlite+aiosqlite:///...)"
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    
    # Redis配置
    REDIS_URL: RedisDsn = Field(
        default="redis://localhost:6379/0",
        description="Redis连接字符串"
    )
    REDIS_PASSWORD: Optional[str] = None
    
    # 文件存储配置
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: List[str] = Field(
        default=[".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".tif"]
    )
    
    # OCR配置
    OCR_Det_MODEL: str = "ch_PP-OCRv4_det"
    OCR_Rec_MODEL: str = "ch_PP-OCRv4_rec"
    OCR_CLS_MODEL: str = "ch_ppocr_mobile_v2.0_cls"
    OCR_USE_GPU: bool = False
    OCR_BATCH_SIZE: int = 4
    OCR_MIN_CONFIDENCE: float = 0.85  # OCR置信度阈值
    
    # NLP配置
    NLP_MODEL_PATH: str = "./models/nlp"
    LLM_MODEL_NAME: str = "qwen2.5-7b-instruct"
    LLM_API_URL: Optional[str] = None
    LLM_API_KEY: Optional[str] = None
    LLM_MAX_TOKENS: int = 2048
    LLM_TEMPERATURE: float = 0.1
    
    # 审核配置
    AUDIT_AUTO_PASS_THRESHOLD: float = 0.95  # 自动通过阈值
    AUDIT_MANUAL_REVIEW_THRESHOLD: float = 0.70  # 人工复核阈值
    AUDIT_MAX_PROCESSING_TIME: int = 120  # 最大处理时间(秒)
    
    # 财务规则配置
    MAX_SINGLE_AMOUNT: float = 50000.0  # 单笔最大金额
    MAX_DAILY_AMOUNT: float = 100000.0  # 单日最大金额
    MAX_MONTHLY_AMOUNT: float = 500000.0  # 单月最大金额
    REIMBURSEMENT_DEADLINE_DAYS: int = 90  # 报销期限(天)
    
    # 外部服务配置
    TAX_VERIFY_API_URL: str = "https://fpcy.einv-china.com.cn/"
    TAX_VERIFY_ENABLED: bool = False
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    
    # 性能配置
    WORKERS: int = 4
    MAX_CONCURRENT_AUDITS: int = 10
    
    @property
    def DATABASE_URI(self) -> str:
        """获取数据库URI字符串"""
        return str(self.DATABASE_URL)
    
    @property
    def ASYNC_DATABASE_URI(self) -> str:
        """获取异步数据库URI"""
        uri = str(self.DATABASE_URL)
        # PostgreSQL: 确保使用 asyncpg
        if uri.startswith("postgresql://"):
            uri = uri.replace("postgresql://", "postgresql+asyncpg://", 1)
        # SQLite: 确保使用 aiosqlite
        elif uri.startswith("sqlite:///") and "aiosqlite" not in uri:
            uri = uri.replace("sqlite:///", "sqlite+aiosqlite:///")
        return uri


# 全局配置实例
settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings

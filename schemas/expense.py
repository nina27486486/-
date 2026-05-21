"""
报销单相关Pydantic模型 (API请求/响应)
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

from app.models.base import (
    ExpenseStatus, ExpenseCategory, InvoiceType, 
    AuditResult, IssueType, UserRole
)


# ==================== 基础Schema ====================

class BaseSchema(BaseModel):
    """基础Schema"""
    model_config = ConfigDict(from_attributes=True)


# ==================== 发票Schema ====================

class InvoiceBase(BaseSchema):
    """发票基础信息"""
    invoice_type: InvoiceType
    invoice_code: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[datetime] = None
    amount: float = Field(..., ge=0)
    tax_amount: Optional[float] = Field(None, ge=0)
    total_amount: float = Field(..., ge=0)
    seller_name: Optional[str] = None
    seller_tax_id: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_tax_id: Optional[str] = None


class InvoiceCreate(InvoiceBase):
    """创建发票"""
    expense_id: int
    image_path: str


class InvoiceResponse(InvoiceBase):
    """发票响应"""
    id: int
    expense_id: int
    is_verified: bool
    verification_result: Optional[Dict[str, Any]] = None
    verification_time: Optional[datetime] = None
    ocr_confidence: float
    image_path: str
    created_at: datetime


# ==================== 审核意见Schema ====================

class AuditOpinionBase(BaseSchema):
    """审核意见基础"""
    issue_type: IssueType
    severity: str = "warning"
    title: str
    description: str
    suggestion: Optional[str] = None
    rule_reference: Optional[str] = None
    field_name: Optional[str] = None
    field_value: Optional[str] = None


class AuditOpinionCreate(AuditOpinionBase):
    """创建审核意见"""
    audit_id: int


class AuditOpinionResponse(AuditOpinionBase):
    """审核意见响应"""
    id: int
    audit_id: int
    created_at: datetime


# ==================== 审核记录Schema ====================

class AuditRecordBase(BaseSchema):
    """审核记录基础"""
    audit_type: str = "auto"  # auto/manual
    result: AuditResult
    risk_score: float = Field(0.0, ge=0, le=1)
    check_results: Dict[str, Any] = Field(default_factory=dict)
    extracted_data: Optional[Dict[str, Any]] = None


class AuditRecordCreate(AuditRecordBase):
    """创建审核记录"""
    expense_id: int
    auditor_id: Optional[int] = None
    start_time: datetime


class AuditRecordResponse(AuditRecordBase):
    """审核记录响应"""
    id: int
    expense_id: int
    auditor_id: Optional[int]
    start_time: datetime
    end_time: Optional[datetime]
    processing_time: int
    opinions: List[AuditOpinionResponse] = []
    created_at: datetime


# ==================== 报销单Schema ====================

class ExpenseReportBase(BaseSchema):
    """报销单基础信息"""
    category: ExpenseCategory
    total_amount: float = Field(..., ge=0)
    currency: str = "CNY"
    description: Optional[str] = None
    project_code: Optional[str] = None
    budget_account: Optional[str] = None


class ExpenseReportCreate(ExpenseReportBase):
    """创建报销单"""
    submit_date: datetime = Field(default_factory=datetime.now)


class ExpenseReportUpdate(BaseSchema):
    """更新报销单"""
    category: Optional[ExpenseCategory] = None
    description: Optional[str] = None
    status: Optional[ExpenseStatus] = None


class ExpenseReportResponse(ExpenseReportBase):
    """报销单响应"""
    id: int
    report_no: str
    user_id: int
    status: ExpenseStatus
    submit_date: datetime
    audit_result: Optional[AuditResult]
    audit_time: Optional[datetime]
    auditor_id: Optional[int]
    risk_score: float
    processing_time: int
    original_file: str
    file_hash: str
    metadata: Optional[Dict[str, Any]]
    invoices: List[InvoiceResponse] = []
    audit_records: List[AuditRecordResponse] = []
    created_at: datetime
    updated_at: datetime


class ExpenseReportListResponse(BaseSchema):
    """报销单列表响应"""
    id: int
    report_no: str
    category: ExpenseCategory
    total_amount: float
    status: ExpenseStatus
    submit_date: datetime
    risk_score: float
    created_at: datetime


# ==================== 审核请求/响应Schema ====================

class AuditRequest(BaseSchema):
    """审核请求"""
    expense_id: int
    auto_approve: bool = False  # 是否允许自动通过


class AuditCheckItem(BaseSchema):
    """审核检查项"""
    check_name: str
    status: str  # passed/failed/skipped
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class AuditResponse(BaseSchema):
    """审核响应"""
    expense_id: int
    result: AuditResult
    risk_score: float
    confidence: float
    processing_time: int  # 毫秒
    checks: List[AuditCheckItem] = []
    opinions: List[AuditOpinionResponse] = []
    extracted_data: Optional[Dict[str, Any]] = None


# ==================== 文件上传Schema ====================

class FileUploadResponse(BaseSchema):
    """文件上传响应"""
    file_id: str
    filename: str
    file_path: str
    file_hash: str
    file_size: int
    mime_type: str


# ==================== 统计报表Schema ====================

class ExpenseStatistics(BaseSchema):
    """报销统计"""
    total_count: int
    total_amount: float
    by_category: Dict[str, Dict[str, float]]
    by_status: Dict[str, int]
    by_month: Dict[str, Dict[str, float]]


class AuditStatistics(BaseSchema):
    """审核统计"""
    total_audited: int
    auto_passed: int
    manual_review: int
    rejected: int
    average_processing_time: float
    accuracy_rate: float


# ==================== 分页Schema ====================

class PaginationParams(BaseSchema):
    """分页参数"""
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class PaginatedResponse(BaseSchema):
    """分页响应"""
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int

"""
基础数据模型定义
"""
from datetime import datetime
from enum import Enum as PyEnum
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Integer, String, func, Boolean, Float, Text, ForeignKey, JSON, Enum
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(AsyncAttrs, DeclarativeBase):
    """SQLAlchemy基础模型类"""
    
    # 通用字段
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now(),
        onupdate=func.now()
    )
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            column.name: getattr(self, column.name)
            for column in self.__table__.columns
        }


class ExpenseStatus(str, PyEnum):
    """报销单状态枚举"""
    PENDING = "pending"           # 待审核
    PROCESSING = "processing"     # 处理中
    AUTO_PASSED = "auto_passed"   # 自动通过
    MANUAL_REVIEW = "manual_review"  # 需人工复核
    REJECTED = "rejected"         # 已驳回
    APPROVED = "approved"         # 已通过
    ARCHIVED = "archived"         # 已归档


class InvoiceType(str, PyEnum):
    """发票类型枚举"""
    VAT_SPECIAL = "vat_special"       # 增值税专用发票
    VAT_NORMAL = "vat_normal"         # 增值税普通发票
    ELECTRONIC = "electronic"         # 电子普通发票
    TOLL = "toll"                     # 通行费发票
    TAXI = "taxi"                     # 出租车发票
    TRAIN = "train"                   # 火车票
    FLIGHT = "flight"                 # 机票
    HOTEL = "hotel"                   # 住宿发票
    CATERING = "catering"             # 餐饮发票
    OFFICE = "office"                 # 办公用品
    TRANSPORT = "transport"           # 交通费
    OTHER = "other"                   # 其他


class ExpenseCategory(str, PyEnum):
    """费用类别枚举"""
    TRAVEL = "travel"                 # 差旅费
    ENTERTAINMENT = "entertainment"   # 业务招待费
    OFFICE = "office"                 # 办公费
    COMMUNICATION = "communication"   # 通讯费
    TRANSPORT = "transport"           # 交通费
    TRAINING = "training"             # 培训费
    MEETING = "meeting"               # 会议费
    MARKETING = "marketing"           # 市场推广费
    OTHER = "other"                   # 其他


class AuditResult(str, PyEnum):
    """审核结果枚举"""
    PASSED = "passed"                 # 通过
    REJECTED = "rejected"             # 不通过
    NEED_REVIEW = "need_review"       # 需人工复核


class IssueType(str, PyEnum):
    """问题类型枚举"""
    AMOUNT_ERROR = "amount_error"           # 金额错误
    DATE_ERROR = "date_error"               # 日期错误
    INVOICE_INVALID = "invoice_invalid"     # 发票无效
    DUPLICATE = "duplicate"                 # 重复报销
    MISSING_INFO = "missing_info"           # 信息缺失
    POLICY_VIOLATION = "policy_violation"   # 违反政策
    APPROVAL_INCOMPLETE = "approval_incomplete"  # 审批不完整
    OCR_LOW_CONFIDENCE = "ocr_low_confidence"    # OCR置信度低
    ANOMALY_DETECTED = "anomaly_detected"   # 异常检测


class UserRole(str, PyEnum):
    """用户角色枚举"""
    EMPLOYEE = "employee"         # 普通员工
    MANAGER = "manager"           # 部门经理
    FINANCE = "finance"           # 财务人员
    ADMIN = "admin"               # 系统管理员


# ==================== 数据模型 ====================

class User(Base):
    """用户模型"""
    __tablename__ = "users"
    
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    department: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.EMPLOYEE)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    approval_limit: Mapped[float] = mapped_column(Float, default=10000.0)
    
    # 关系
    expense_reports: Mapped[list["ExpenseReport"]] = relationship("ExpenseReport", back_populates="user")
    audit_records: Mapped[list["AuditRecord"]] = relationship("AuditRecord", back_populates="auditor")


class ExpenseReport(Base):
    """报销单模型"""
    __tablename__ = "expense_reports"
    
    # 基本信息
    report_no: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    category: Mapped[ExpenseCategory] = mapped_column(Enum(ExpenseCategory), nullable=False)
    
    # 金额信息
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="CNY")
    
    # 状态信息
    status: Mapped[ExpenseStatus] = mapped_column(Enum(ExpenseStatus), default=ExpenseStatus.PENDING)
    submit_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    # 描述信息
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    budget_account: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    # 审核信息
    audit_result: Mapped[Optional[AuditResult]] = mapped_column(Enum(AuditResult), nullable=True)
    audit_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    auditor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    processing_time: Mapped[int] = mapped_column(Integer, default=0)  # 处理时间(秒)
    
    # 文件信息
    original_file: Mapped[str] = mapped_column(String(500), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    
    # 元数据
    metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # 关系
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], back_populates="expense_reports")
    invoices: Mapped[list["Invoice"]] = relationship("Invoice", back_populates="expense_report")
    audit_records: Mapped[list["AuditRecord"]] = relationship("AuditRecord", back_populates="expense_report")


class Invoice(Base):
    """发票模型"""
    __tablename__ = "invoices"
    
    # 关联信息
    expense_id: Mapped[int] = mapped_column(ForeignKey("expense_reports.id"), nullable=False)
    
    # 发票基本信息
    invoice_type: Mapped[InvoiceType] = mapped_column(Enum(InvoiceType), nullable=False)
    invoice_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    invoice_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # 金额信息
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    tax_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    
    # 销售方信息
    seller_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    seller_tax_id: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    
    # 购买方信息
    buyer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    buyer_tax_id: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    
    # 验证信息
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    verification_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # OCR信息
    ocr_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    ocr_raw_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # 文件信息
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # 关系
    expense_report: Mapped["ExpenseReport"] = relationship("ExpenseReport", back_populates="invoices")


class AuditRecord(Base):
    """审核记录模型"""
    __tablename__ = "audit_records"
    
    expense_id: Mapped[int] = mapped_column(ForeignKey("expense_reports.id"), nullable=False)
    auditor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    
    # 审核信息
    audit_type: Mapped[str] = mapped_column(String(50), nullable=False)  # auto/manual
    result: Mapped[AuditResult] = mapped_column(Enum(AuditResult), nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    
    # 处理信息
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_time: Mapped[int] = mapped_column(Integer, default=0)  # 处理时间(毫秒)
    
    # 详细结果
    check_results: Mapped[dict] = mapped_column(JSON, default=dict)  # 各检查项结果
    extracted_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # 提取的数据
    
    # 关系
    expense_report: Mapped["ExpenseReport"] = relationship("ExpenseReport", back_populates="audit_records")
    auditor: Mapped[Optional["User"]] = relationship("User", back_populates="audit_records")
    opinions: Mapped[list["AuditOpinion"]] = relationship("AuditOpinion", back_populates="audit_record")


class AuditOpinion(Base):
    """审核意见模型"""
    __tablename__ = "audit_opinions"
    
    audit_id: Mapped[int] = mapped_column(ForeignKey("audit_records.id"), nullable=False)
    
    # 问题信息
    issue_type: Mapped[IssueType] = mapped_column(Enum(IssueType), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="warning")  # error/warning/info
    
    # 描述信息
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # 规则引用
    rule_reference: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    
    # 位置信息 (用于定位问题)
    field_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    field_value: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # 关系
    audit_record: Mapped["AuditRecord"] = relationship("AuditRecord", back_populates="opinions")


class FinancialRule(Base):
    """财务规则模型"""
    __tablename__ = "financial_rules"
    
    rule_code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(50), nullable=False)  # hard/soft/dynamic
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # amount/date/approval/etc
    
    # 规则定义
    condition: Mapped[dict] = mapped_column(JSON, nullable=False)  # 规则条件
    action: Mapped[str] = mapped_column(String(50), nullable=False)  # pass/reject/review
    
    # 规则配置
    priority: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # 描述信息
    description: Mapped[str] = mapped_column(Text, nullable=False)
    example: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # 统计信息
    trigger_count: Mapped[int] = mapped_column(Integer, default=0)
    last_triggered: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """审计日志模型"""
    __tablename__ = "audit_logs"
    
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)  # expense/invoice/etc
    resource_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # 详细信息
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

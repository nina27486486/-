"""
报销单API路由
"""
import os
import hashlib
import shutil
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.base import (
    ExpenseReport, ExpenseStatus, Invoice, User, 
    AuditRecord, AuditOpinion, AuditResult
)
from app.schemas.expense import (
    ExpenseReportCreate, ExpenseReportResponse, ExpenseReportUpdate,
    ExpenseReportListResponse, FileUploadResponse, AuditRequest, AuditResponse,
    AuditCheckItem, AuditOpinionResponse, PaginationParams, PaginatedResponse
)
from app.agents.audit_agent import AuditAgent, AuditContext, get_audit_agent

logger = get_logger(__name__)
router = APIRouter()


def generate_report_no() -> str:
    """生成报销单号"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    random_suffix = os.urandom(4).hex().upper()
    return f"BX{timestamp}{random_suffix}"


def calculate_file_hash(file_path: str) -> str:
    """计算文件哈希"""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """
    上传报销单文件
    
    支持格式: PDF, JPG, PNG, TIFF
    最大文件大小: 50MB
    """
    # 验证文件类型
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件格式: {file_ext}"
        )
    
    # 验证文件大小
    file_size = 0
    content = await file.read()
    file_size = len(content)
    
    if file_size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件大小超过限制: {file_size / 1024 / 1024:.2f}MB > {settings.MAX_FILE_SIZE / 1024 / 1024:.2f}MB"
        )
    
    # 保存文件
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    file_id = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{os.urandom(4).hex()}"
    file_path = upload_dir / f"{file_id}{file_ext}"
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # 计算文件哈希
    file_hash = calculate_file_hash(str(file_path))
    
    logger.info(f"File uploaded: {file.filename} -> {file_path}")
    
    return FileUploadResponse(
        file_id=file_id,
        filename=file.filename,
        file_path=str(file_path),
        file_hash=file_hash,
        file_size=file_size,
        mime_type=file.content_type or "application/octet-stream"
    )


@router.post("/submit", response_model=ExpenseReportResponse)
async def submit_expense(
    category: str = Form(...),
    description: Optional[str] = Form(None),
    total_amount: float = Form(...),
    file_ids: str = Form(...),  # 逗号分隔的文件ID
    user_id: int = Form(...),  # 实际应从token获取
    db: AsyncSession = Depends(get_db)
):
    """
    提交报销单
    
    创建报销单记录并触发自动审核
    """
    try:
        # 验证用户
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        # 解析文件路径
        file_paths = []
        upload_dir = Path(settings.UPLOAD_DIR)
        
        for file_id in file_ids.split(","):
            # 查找文件
            matching_files = list(upload_dir.glob(f"{file_id}*"))
            if not matching_files:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"文件不存在: {file_id}"
                )
            file_paths.append(str(matching_files[0]))
        
        # 创建报销单
        report_no = generate_report_no()
        
        expense = ExpenseReport(
            report_no=report_no,
            user_id=user_id,
            category=category,
            total_amount=total_amount,
            description=description,
            status=ExpenseStatus.PENDING,
            submit_date=datetime.now(),
            original_file=",".join(file_paths),
            file_hash=calculate_file_hash(file_paths[0]) if file_paths else "",
        )
        
        db.add(expense)
        await db.commit()
        await db.refresh(expense)
        
        logger.info(f"Expense report created: {report_no}")
        
        # 触发自动审核 (异步)
        # 实际生产环境应使用消息队列
        # 这里简化处理，直接调用
        
        return ExpenseReportResponse.model_validate(expense)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to submit expense: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"提交失败: {str(e)}"
        )


@router.post("/{expense_id}/audit", response_model=AuditResponse)
async def audit_expense(
    expense_id: int,
    request: AuditRequest,
    db: AsyncSession = Depends(get_db),
    agent: AuditAgent = Depends(get_audit_agent)
):
    """
    执行报销单审核
    
    调用智能审核Agent进行自动审核
    """
    try:
        # 查询报销单
        result = await db.execute(
            select(ExpenseReport).where(ExpenseReport.id == expense_id)
        )
        expense = result.scalar_one_or_none()
        
        if not expense:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="报销单不存在"
            )
        
        # 更新状态为处理中
        expense.status = ExpenseStatus.PROCESSING
        await db.commit()
        
        # 准备审核上下文
        file_paths = expense.original_file.split(",") if expense.original_file else []
        
        context = AuditContext(
            expense_id=expense.id,
            report_no=expense.report_no,
            user_id=expense.user_id,
            file_paths=file_paths,
            submit_time=expense.submit_date,
        )
        
        # 执行审核
        audit_result = await agent.audit(context)
        
        # 更新报销单状态
        if audit_result.result == AuditResult.PASSED:
            expense.status = ExpenseStatus.AUTO_PASSED
        elif audit_result.result == AuditResult.REJECTED:
            expense.status = ExpenseStatus.REJECTED
        else:
            expense.status = ExpenseStatus.MANUAL_REVIEW
        
        expense.audit_result = audit_result.result
        expense.audit_time = datetime.now()
        expense.risk_score = audit_result.risk_score
        expense.processing_time = audit_result.processing_time_ms // 1000
        
        await db.commit()
        
        # 保存审核记录
        audit_record = AuditRecord(
            expense_id=expense.id,
            audit_type="auto",
            result=audit_result.result,
            risk_score=audit_result.risk_score,
            start_time=datetime.now(),
            end_time=datetime.now(),
            processing_time=audit_result.processing_time_ms,
            check_results={"checks": audit_result.check_results},
            extracted_data=audit_result.extracted_data,
        )
        db.add(audit_record)
        await db.commit()
        await db.refresh(audit_record)
        
        # 保存审核意见
        for opinion in audit_result.opinions:
            audit_opinion = AuditOpinion(
                audit_id=audit_record.id,
                issue_type=opinion.issue_type,
                severity=opinion.severity,
                title=opinion.title,
                description=opinion.description,
                suggestion=opinion.suggestion,
                rule_reference=opinion.rule_reference,
                field_name=opinion.field_name,
                field_value=opinion.field_value,
            )
            db.add(audit_opinion)
        
        await db.commit()
        
        # 构建响应
        checks = [
            AuditCheckItem(
                check_name=check["check_name"],
                status=check["status"],
                message=check["message"],
                details=check.get("details", {})
            )
            for check in audit_result.check_results
        ]
        
        opinions = [
            AuditOpinionResponse.model_validate({
                "id": op.opinion_id,
                "audit_id": audit_record.id,
                "issue_type": op.issue_type,
                "severity": op.severity,
                "title": op.title,
                "description": op.description,
                "suggestion": op.suggestion,
                "rule_reference": op.rule_reference,
                "field_name": op.field_name,
                "field_value": op.field_value,
                "created_at": op.created_at
            })
            for op in audit_result.opinions
        ]
        
        return AuditResponse(
            expense_id=expense.id,
            result=audit_result.result,
            risk_score=audit_result.risk_score,
            confidence=audit_result.confidence,
            processing_time=audit_result.processing_time_ms,
            checks=checks,
            opinions=opinions,
            extracted_data=audit_result.extracted_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Audit failed for expense {expense_id}: {e}")
        
        # 更新状态为需人工复核
        if expense:
            expense.status = ExpenseStatus.MANUAL_REVIEW
            await db.commit()
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"审核失败: {str(e)}"
        )


@router.get("/{expense_id}", response_model=ExpenseReportResponse)
async def get_expense(
    expense_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取报销单详情"""
    result = await db.execute(
        select(ExpenseReport).where(ExpenseReport.id == expense_id)
    )
    expense = result.scalar_one_or_none()
    
    if not expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="报销单不存在"
        )
    
    return ExpenseReportResponse.model_validate(expense)


@router.get("", response_model=PaginatedResponse)
async def list_expenses(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    user_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """获取报销单列表"""
    # 构建查询
    query = select(ExpenseReport)
    
    if status:
        query = query.where(ExpenseReport.status == status)
    if user_id:
        query = query.where(ExpenseReport.user_id == user_id)
    
    # 获取总数
    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar()
    
    # 分页查询
    query = query.order_by(ExpenseReport.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(query)
    expenses = result.scalars().all()
    
    items = [ExpenseReportListResponse.model_validate(e) for e in expenses]
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.post("/{expense_id}/manual-review")
async def manual_review(
    expense_id: int,
    result: str,  # approved/rejected
    comment: Optional[str] = None,
    auditor_id: int = Form(...),  # 实际应从token获取
    db: AsyncSession = Depends(get_db)
):
    """
    人工复核
    
    财务人员人工审核报销单
    """
    # 查询报销单
    expense_result = await db.execute(
        select(ExpenseReport).where(ExpenseReport.id == expense_id)
    )
    expense = expense_result.scalar_one_or_none()
    
    if not expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="报销单不存在"
        )
    
    # 更新状态
    if result == "approved":
        expense.status = ExpenseStatus.APPROVED
        expense.audit_result = AuditResult.PASSED
    else:
        expense.status = ExpenseStatus.REJECTED
        expense.audit_result = AuditResult.REJECTED
    
    expense.audit_time = datetime.now()
    expense.auditor_id = auditor_id
    
    await db.commit()
    
    # 保存人工审核记录
    audit_record = AuditRecord(
        expense_id=expense.id,
        auditor_id=auditor_id,
        audit_type="manual",
        result=expense.audit_result,
        start_time=datetime.now(),
        end_time=datetime.now(),
        check_results={"comment": comment, "manual_result": result},
    )
    db.add(audit_record)
    await db.commit()
    
    return {"message": "审核完成", "result": result}


# 导入func
from sqlalchemy import func

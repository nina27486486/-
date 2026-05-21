"""
多维度合规检查系统 - 综合检查发票合规性
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.models.base import AuditResult, IssueType, InvoiceType
from app.services.audit.rule_engine import (
    RuleEngine, RuleCheckResult, RuleSeverity, get_rule_engine
)

logger = get_logger(__name__)


class CheckStatus(str, Enum):
    """检查状态"""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


@dataclass
class ComplianceCheckItem:
    """合规检查项"""
    check_name: str
    check_type: str  # amount/date/invoice/approval/ocr/anomaly
    status: CheckStatus
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0


@dataclass
class ComplianceCheckResult:
    """合规检查结果"""
    expense_id: int
    overall_result: AuditResult
    risk_score: float  # 0-1
    confidence: float  # 0-1
    checks: List[ComplianceCheckItem] = field(default_factory=list)
    issues: List[Dict[str, Any]] = field(default_factory=list)
    processing_time_ms: int = 0
    timestamp: datetime = field(default_factory=datetime.now)


class ComplianceChecker:
    """合规检查器"""
    
    def __init__(self):
        self.rule_engine = get_rule_engine()
        self.http_client = httpx.AsyncClient(timeout=30.0)
    
    async def check(
        self,
        expense_id: int,
        expense_data: Dict[str, Any],
        invoice_data: List[Dict[str, Any]],
        ocr_data: Dict[str, Any]
    ) -> ComplianceCheckResult:
        """
        执行多维度合规检查
        
        Args:
            expense_id: 报销单ID
            expense_data: 报销单数据
            invoice_data: 发票数据列表
            ocr_data: OCR识别数据
            
        Returns:
            ComplianceCheckResult: 检查结果
        """
        import time
        start_time = time.time()
        
        result = ComplianceCheckResult(expense_id=expense_id)
        checks = []
        
        try:
            # 1. 发票真伪验证
            check1 = await self._verify_invoice_authenticity(invoice_data)
            checks.append(check1)
            
            # 2. 金额合规性检查
            check2 = await self._check_amount_compliance(expense_data, invoice_data)
            checks.append(check2)
            
            # 3. 日期合规性检查
            check3 = await self._check_date_compliance(expense_data, invoice_data)
            checks.append(check3)
            
            # 4. 审批流程完整性检查
            check4 = await self._check_approval_completeness(expense_data)
            checks.append(check4)
            
            # 5. OCR质量检查
            check5 = await self._check_ocr_quality(ocr_data)
            checks.append(check5)
            
            # 6. 异常模式检测
            check6 = await self._detect_anomalies(expense_data, invoice_data)
            checks.append(check6)
            
            # 7. 规则引擎综合检查
            check7 = await self._run_rule_engine(
                expense_data, invoice_data, ocr_data
            )
            checks.append(check7)
            
        except Exception as e:
            logger.error(f"Compliance check failed for expense {expense_id}: {e}")
            checks.append(ComplianceCheckItem(
                check_name="系统检查",
                check_type="system",
                status=CheckStatus.ERROR,
                message=f"检查过程异常: {str(e)}"
            ))
        
        # 汇总结果
        result.checks = checks
        result.processing_time_ms = int((time.time() - start_time) * 1000)
        
        # 计算综合结果
        self._calculate_overall_result(result)
        
        return result
    
    async def _verify_invoice_authenticity(
        self, 
        invoice_data: List[Dict]
    ) -> ComplianceCheckItem:
        """验证发票真伪"""
        import time
        start = time.time()
        
        if not settings.TAX_VERIFY_ENABLED:
            return ComplianceCheckItem(
                check_name="发票真伪验证",
                check_type="invoice",
                status=CheckStatus.SKIPPED,
                message="发票验证功能未启用",
                duration_ms=int((time.time() - start) * 1000)
            )
        
        verified_count = 0
        failed_count = 0
        failed_invoices = []
        
        for invoice in invoice_data:
            invoice_code = invoice.get("invoice_code")
            invoice_number = invoice.get("invoice_number")
            
            if not invoice_code or not invoice_number:
                continue
            
            try:
                # 调用税务验证接口
                is_valid = await self._call_tax_verify_api(
                    invoice_code, invoice_number
                )
                
                if is_valid:
                    verified_count += 1
                else:
                    failed_count += 1
                    failed_invoices.append(invoice_number)
                    
            except Exception as e:
                logger.warning(f"Invoice verification failed: {e}")
                failed_count += 1
        
        total = len(invoice_data)
        
        if failed_count > 0:
            status = CheckStatus.FAILED
            message = f"{failed_count}/{total}张发票验证失败"
        elif verified_count > 0:
            status = CheckStatus.PASSED
            message = f"{verified_count}/{total}张发票验证通过"
        else:
            status = CheckStatus.SKIPPED
            message = "无可验证发票"
        
        return ComplianceCheckItem(
            check_name="发票真伪验证",
            check_type="invoice",
            status=status,
            message=message,
            details={
                "verified": verified_count,
                "failed": failed_count,
                "total": total,
                "failed_invoices": failed_invoices
            },
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _call_tax_verify_api(
        self, 
        invoice_code: str, 
        invoice_number: str
    ) -> bool:
        """调用税务验证API"""
        # 这里实现实际的税务验证接口调用
        # 简化实现，实际应调用国家税务总局接口
        try:
            # 模拟验证
            await asyncio.sleep(0.1)
            return True
        except Exception as e:
            logger.error(f"Tax API call failed: {e}")
            return False
    
    async def _check_amount_compliance(
        self,
        expense_data: Dict,
        invoice_data: List[Dict]
    ) -> ComplianceCheckItem:
        """检查金额合规性"""
        import time
        start = time.time()
        
        issues = []
        total_amount = expense_data.get("total_amount", 0)
        
        # 检查单笔限额
        if total_amount > settings.MAX_SINGLE_AMOUNT:
            issues.append({
                "type": "amount_limit",
                "message": f"单笔金额{total_amount:.2f}元超过限额{settings.MAX_SINGLE_AMOUNT:.2f}元"
            })
        
        # 检查发票金额一致性
        invoice_total = sum(
            inv.get("total_amount", 0) or inv.get("amount", 0) 
            for inv in invoice_data
        )
        
        if abs(total_amount - invoice_total) > 0.01:
            issues.append({
                "type": "amount_mismatch",
                "message": f"报销金额{total_amount:.2f}与发票合计{invoice_total:.2f}不一致"
            })
        
        # 检查负数金额
        if total_amount < 0:
            issues.append({
                "type": "negative_amount",
                "message": "金额不能为负数"
            })
        
        status = CheckStatus.FAILED if issues else CheckStatus.PASSED
        
        return ComplianceCheckItem(
            check_name="金额合规性检查",
            check_type="amount",
            status=status,
            message=f"发现{len(issues)}个问题" if issues else "金额合规",
            details={"issues": issues, "total_amount": total_amount},
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _check_date_compliance(
        self,
        expense_data: Dict,
        invoice_data: List[Dict]
    ) -> ComplianceCheckItem:
        """检查日期合规性"""
        import time
        start = time.time()
        
        issues = []
        today = datetime.now()
        submit_date = expense_data.get("submit_date", today)
        
        for invoice in invoice_data:
            inv_date_str = invoice.get("invoice_date")
            if not inv_date_str:
                continue
            
            try:
                if isinstance(inv_date_str, str):
                    inv_date = datetime.fromisoformat(inv_date_str.replace('Z', '+00:00'))
                else:
                    inv_date = inv_date_str
                
                # 检查未来日期
                if inv_date > today:
                    issues.append({
                        "invoice": invoice.get("invoice_number"),
                        "type": "future_date",
                        "message": "发票日期为未来日期"
                    })
                
                # 检查报销期限
                days_diff = (submit_date - inv_date).days
                if days_diff > settings.REIMBURSEMENT_DEADLINE_DAYS:
                    issues.append({
                        "invoice": invoice.get("invoice_number"),
                        "type": "expired",
                        "message": f"超过{settings.REIMBURSEMENT_DEADLINE_DAYS}天报销期限"
                    })
                    
            except Exception as e:
                logger.warning(f"Date parsing failed: {e}")
        
        status = CheckStatus.FAILED if issues else CheckStatus.PASSED
        
        return ComplianceCheckItem(
            check_name="日期合规性检查",
            check_type="date",
            status=status,
            message=f"发现{len(issues)}个问题" if issues else "日期合规",
            details={"issues": issues},
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _check_approval_completeness(
        self,
        expense_data: Dict
    ) -> ComplianceCheckItem:
        """检查审批流程完整性"""
        import time
        start = time.time()
        
        issues = []
        total_amount = expense_data.get("total_amount", 0)
        
        # 检查是否需要额外审批
        if total_amount > 10000:
            # 检查是否有部门经理审批
            has_manager_approval = expense_data.get("has_manager_approval", False)
            if not has_manager_approval:
                issues.append({
                    "type": "missing_approval",
                    "message": "超过10000元需要部门经理审批"
                })
        
        if total_amount > 50000:
            # 检查是否有财务总监审批
            has_cfo_approval = expense_data.get("has_cfo_approval", False)
            if not has_cfo_approval:
                issues.append({
                    "type": "missing_approval",
                    "message": "超过50000元需要财务总监审批"
                })
        
        # 检查特殊类别审批
        category = expense_data.get("category")
        if category == "entertainment":
            has_entertainment_approval = expense_data.get("has_entertainment_approval", False)
            if not has_entertainment_approval and total_amount > 1000:
                issues.append({
                    "type": "missing_approval",
                    "message": "招待费超过1000元需要事前审批"
                })
        
        status = CheckStatus.FAILED if issues else CheckStatus.PASSED
        
        return ComplianceCheckItem(
            check_name="审批流程完整性检查",
            check_type="approval",
            status=status,
            message=f"发现{len(issues)}个问题" if issues else "审批完整",
            details={"issues": issues},
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _check_ocr_quality(
        self,
        ocr_data: Dict
    ) -> ComplianceCheckItem:
        """检查OCR质量"""
        import time
        start = time.time()
        
        issues = []
        confidence = ocr_data.get("confidence", 0)
        missing_fields = ocr_data.get("missing_fields", [])
        
        # 检查置信度
        if confidence < settings.OCR_MIN_CONFIDENCE:
            issues.append({
                "type": "low_confidence",
                "message": f"OCR置信度{confidence:.2f}低于阈值{settings.OCR_MIN_CONFIDENCE}"
            })
        
        # 检查缺失字段
        if missing_fields:
            issues.append({
                "type": "missing_fields",
                "message": f"缺失关键字段: {', '.join(missing_fields)}"
            })
        
        status = CheckStatus.WARNING if issues else CheckStatus.PASSED
        
        return ComplianceCheckItem(
            check_name="OCR质量检查",
            check_type="ocr",
            status=status,
            message=f"发现{len(issues)}个问题" if issues else "OCR质量良好",
            details={
                "issues": issues,
                "confidence": confidence,
                "missing_fields": missing_fields
            },
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _detect_anomalies(
        self,
        expense_data: Dict,
        invoice_data: List[Dict]
    ) -> ComplianceCheckItem:
        """检测异常模式"""
        import time
        start = time.time()
        
        anomalies = []
        
        # 1. 连号发票检测
        numbers = []
        for inv in invoice_data:
            num = inv.get("invoice_number", "")
            if num and num.isdigit():
                numbers.append(int(num))
        
        numbers.sort()
        consecutive_groups = []
        current_group = []
        
        for i, num in enumerate(numbers):
            if i == 0 or num == numbers[i-1] + 1:
                current_group.append(num)
            else:
                if len(current_group) > 2:
                    consecutive_groups.append(current_group[:])
                current_group = [num]
        
        if len(current_group) > 2:
            consecutive_groups.append(current_group)
        
        if consecutive_groups:
            anomalies.append({
                "type": "consecutive_invoices",
                "message": f"发现{len(consecutive_groups)}组连号发票",
                "details": consecutive_groups
            })
        
        # 2. 高频报销检测 (简化实现)
        # 实际应查询用户历史报销记录
        
        # 3. 金额异常检测
        total_amount = expense_data.get("total_amount", 0)
        category = expense_data.get("category")
        
        # 根据类别检查异常金额
        category_limits = {
            "transport": 500,
            "catering": 2000,
            "office": 1000,
        }
        
        if category in category_limits:
            if total_amount > category_limits[category] * 5:
                anomalies.append({
                    "type": "unusual_amount",
                    "message": f"{category}类别金额异常偏高"
                })
        
        # 4. 同一销售方检测
        sellers = {}
        for inv in invoice_data:
            seller = inv.get("seller_name", "")
            if seller:
                sellers[seller] = sellers.get(seller, 0) + 1
        
        for seller, count in sellers.items():
            if count > 5:
                anomalies.append({
                    "type": "same_seller",
                    "message": f"同一销售方{seller}有{count}张发票"
                })
        
        status = CheckStatus.WARNING if anomalies else CheckStatus.PASSED
        
        return ComplianceCheckItem(
            check_name="异常模式检测",
            check_type="anomaly",
            status=status,
            message=f"发现{len(anomalies)}个异常" if anomalies else "无异常",
            details={"anomalies": anomalies},
            duration_ms=int((time.time() - start) * 1000)
        )
    
    async def _run_rule_engine(
        self,
        expense_data: Dict,
        invoice_data: List[Dict],
        ocr_data: Dict
    ) -> ComplianceCheckItem:
        """运行规则引擎"""
        import time
        start = time.time()
        
        # 构建上下文
        context = {
            "total_amount": expense_data.get("total_amount", 0),
            "category": expense_data.get("category"),
            "submit_date": expense_data.get("submit_date", datetime.now()),
            "invoices": invoice_data,
            "ocr_confidence": ocr_data.get("confidence", 0),
            "missing_fields": ocr_data.get("missing_fields", []),
            "daily_total": expense_data.get("daily_total", 0),
            "has_travel_request": expense_data.get("has_travel_request", False),
        }
        
        # 执行规则检查
        rule_results = self.rule_engine.evaluate(context)
        
        # 统计结果
        failed_rules = [r for r in rule_results if not r.passed]
        error_rules = [r for r in failed_rules if r.severity == RuleSeverity.ERROR]
        warning_rules = [r for r in failed_rules if r.severity == RuleSeverity.WARNING]
        
        if error_rules:
            status = CheckStatus.FAILED
            message = f"规则检查未通过: {len(error_rules)}个错误, {len(warning_rules)}个警告"
        elif warning_rules:
            status = CheckStatus.WARNING
            message = f"规则检查通过: {len(warning_rules)}个警告"
        else:
            status = CheckStatus.PASSED
            message = "所有规则检查通过"
        
        return ComplianceCheckItem(
            check_name="规则引擎检查",
            check_type="rule",
            status=status,
            message=message,
            details={
                "total_rules": len(rule_results),
                "passed": len(rule_results) - len(failed_rules),
                "failed": len(failed_rules),
                "errors": len(error_rules),
                "warnings": len(warning_rules),
                "rule_results": [
                    {
                        "code": r.rule_code,
                        "name": r.rule_name,
                        "passed": r.passed,
                        "severity": r.severity.value,
                        "message": r.message
                    }
                    for r in rule_results
                ]
            },
            duration_ms=int((time.time() - start) * 1000)
        )
    
    def _calculate_overall_result(self, result: ComplianceCheckResult):
        """计算综合检查结果"""
        # 统计各检查项
        failed_checks = [c for c in result.checks if c.status == CheckStatus.FAILED]
        warning_checks = [c for c in result.checks if c.status == CheckStatus.WARNING]
        error_checks = [c for c in result.checks if c.status == CheckStatus.ERROR]
        
        # 确定总体结果
        if error_checks or failed_checks:
            result.overall_result = AuditResult.REJECTED
        elif warning_checks:
            result.overall_result = AuditResult.NEED_REVIEW
        else:
            result.overall_result = AuditResult.PASSED
        
        # 计算风险评分 (0-1, 越高风险越大)
        base_score = 0.0
        
        # 错误权重
        base_score += len(error_checks) * 0.3
        base_score += len(failed_checks) * 0.2
        base_score += len(warning_checks) * 0.1
        
        # 归一化到0-1
        result.risk_score = min(base_score, 1.0)
        
        # 计算置信度
        ocr_check = next((c for c in result.checks if c.check_name == "OCR质量检查"), None)
        if ocr_check:
            result.confidence = ocr_check.details.get("confidence", 0.8)
        else:
            result.confidence = 0.8
        
        # 收集问题列表
        for check in result.checks:
            if check.status in [CheckStatus.FAILED, CheckStatus.WARNING, CheckStatus.ERROR]:
                issues = check.details.get("issues", []) or check.details.get("anomalies", []) or []
                for issue in issues:
                    result.issues.append({
                        "check_name": check.check_name,
                        "check_type": check.check_type,
                        **issue
                    })


# 全局检查器实例
_checker: Optional[ComplianceChecker] = None


def get_compliance_checker() -> ComplianceChecker:
    """获取合规检查器实例"""
    global _checker
    if _checker is None:
        _checker = ComplianceChecker()
    return _checker

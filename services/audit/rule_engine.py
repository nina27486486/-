"""
财务规则引擎 - 智能比对财务制度
"""
import re
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from app.core.config import settings
from app.core.logging import get_logger
from app.models.base import ExpenseCategory, IssueType

logger = get_logger(__name__)


class RuleSeverity(str, Enum):
    """规则严重程度"""
    ERROR = "error"       # 错误，必须修复
    WARNING = "warning"   # 警告，建议修复
    INFO = "info"         # 提示信息


class RuleType(str, Enum):
    """规则类型"""
    HARD = "hard"         # 硬性规则，不可违反
    SOFT = "soft"         # 软性规则，可酌情处理
    DYNAMIC = "dynamic"   # 动态规则，基于历史数据


@dataclass
class RuleCheckResult:
    """规则检查结果"""
    rule_code: str
    rule_name: str
    passed: bool
    severity: RuleSeverity
    message: str
    suggestion: Optional[str] = None
    field_name: Optional[str] = None
    field_value: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FinancialRule:
    """财务规则定义"""
    code: str
    name: str
    description: str
    rule_type: RuleType
    category: str
    condition: Dict[str, Any]
    action: str  # pass/reject/review
    priority: int = 100
    enabled: bool = True
    
    def __post_init__(self):
        self._check_func: Optional[Callable] = None
    
    def set_check_function(self, func: Callable):
        """设置检查函数"""
        self._check_func = func
    
    def check(self, context: Dict[str, Any]) -> RuleCheckResult:
        """执行规则检查"""
        if self._check_func:
            return self._check_func(self, context)
        
        return RuleCheckResult(
            rule_code=self.code,
            rule_name=self.name,
            passed=True,
            severity=RuleSeverity.INFO,
            message=f"规则 {self.code} 未实现检查逻辑"
        )


class RuleEngine:
    """规则引擎"""
    
    def __init__(self):
        self.rules: Dict[str, FinancialRule] = {}
        self._register_default_rules()
    
    def register_rule(self, rule: FinancialRule):
        """注册规则"""
        self.rules[rule.code] = rule
        logger.info(f"Registered rule: {rule.code}")
    
    def unregister_rule(self, rule_code: str):
        """注销规则"""
        if rule_code in self.rules:
            del self.rules[rule_code]
    
    def get_rules(self, category: Optional[str] = None) -> List[FinancialRule]:
        """获取规则列表"""
        rules = list(self.rules.values())
        if category:
            rules = [r for r in rules if r.category == category]
        return sorted(rules, key=lambda r: r.priority)
    
    def evaluate(self, context: Dict[str, Any]) -> List[RuleCheckResult]:
        """
        评估所有规则
        
        Args:
            context: 评估上下文，包含报销单、发票等信息
            
        Returns:
            规则检查结果列表
        """
        results = []
        
        for rule in self.get_rules():
            if not rule.enabled:
                continue
            
            try:
                result = rule.check(context)
                results.append(result)
            except Exception as e:
                logger.error(f"Rule {rule.code} evaluation failed: {e}")
                results.append(RuleCheckResult(
                    rule_code=rule.code,
                    rule_name=rule.name,
                    passed=False,
                    severity=RuleSeverity.ERROR,
                    message=f"规则执行异常: {str(e)}"
                ))
        
        return results
    
    def _register_default_rules(self):
        """注册默认规则"""
        
        # ========== 金额规则 ==========
        
        # 规则1: 单笔金额上限
        rule_max_amount = FinancialRule(
            code="AMOUNT_001",
            name="单笔金额上限检查",
            description=f"单笔报销金额不得超过{settings.MAX_SINGLE_AMOUNT}元",
            rule_type=RuleType.HARD,
            category="amount",
            condition={"max_amount": settings.MAX_SINGLE_AMOUNT},
            action="reject",
            priority=10
        )
        rule_max_amount.set_check_function(self._check_max_amount)
        self.register_rule(rule_max_amount)
        
        # 规则2: 单日金额上限
        rule_daily_amount = FinancialRule(
            code="AMOUNT_002",
            name="单日金额上限检查",
            description=f"单日累计报销金额不得超过{settings.MAX_DAILY_AMOUNT}元",
            rule_type=RuleType.HARD,
            category="amount",
            condition={"max_daily": settings.MAX_DAILY_AMOUNT},
            action="reject",
            priority=11
        )
        rule_daily_amount.set_check_function(self._check_daily_amount)
        self.register_rule(rule_daily_amount)
        
        # 规则3: 金额小数位检查
        rule_amount_decimal = FinancialRule(
            code="AMOUNT_003",
            name="金额小数位检查",
            description="金额必须保留两位小数",
            rule_type=RuleType.HARD,
            category="amount",
            condition={},
            action="reject",
            priority=12
        )
        rule_amount_decimal.set_check_function(self._check_amount_decimal)
        self.register_rule(rule_amount_decimal)
        
        # 规则4: 发票金额一致性
        rule_amount_consistency = FinancialRule(
            code="AMOUNT_004",
            name="发票金额一致性检查",
            description="报销单总金额应与发票金额合计一致",
            rule_type=RuleType.HARD,
            category="amount",
            condition={"tolerance": 0.01},
            action="reject",
            priority=13
        )
        rule_amount_consistency.set_check_function(self._check_amount_consistency)
        self.register_rule(rule_amount_consistency)
        
        # ========== 日期规则 ==========
        
        # 规则5: 报销期限检查
        rule_deadline = FinancialRule(
            code="DATE_001",
            name="报销期限检查",
            description=f"发票开具后{settings.REIMBURSEMENT_DEADLINE_DAYS}天内必须报销",
            rule_type=RuleType.HARD,
            category="date",
            condition={"deadline_days": settings.REIMBURSEMENT_DEADLINE_DAYS},
            action="reject",
            priority=20
        )
        rule_deadline.set_check_function(self._check_deadline)
        self.register_rule(rule_deadline)
        
        # 规则6: 发票日期有效性
        rule_date_valid = FinancialRule(
            code="DATE_002",
            name="发票日期有效性检查",
            description="发票日期不能是未来日期",
            rule_type=RuleType.HARD,
            category="date",
            condition={},
            action="reject",
            priority=21
        )
        rule_date_valid.set_check_function(self._check_date_valid)
        self.register_rule(rule_date_valid)
        
        # ========== 发票规则 ==========
        
        # 规则7: 发票代码格式
        rule_invoice_code = FinancialRule(
            code="INVOICE_001",
            name="发票代码格式检查",
            description="发票代码应为10-12位数字",
            rule_type=RuleType.HARD,
            category="invoice",
            condition={},
            action="reject",
            priority=30
        )
        rule_invoice_code.set_check_function(self._check_invoice_code)
        self.register_rule(rule_invoice_code)
        
        # 规则8: 发票号码格式
        rule_invoice_number = FinancialRule(
            code="INVOICE_002",
            name="发票号码格式检查",
            description="发票号码应为8-20位数字",
            rule_type=RuleType.HARD,
            category="invoice",
            condition={},
            action="reject",
            priority=31
        )
        rule_invoice_number.set_check_function(self._check_invoice_number)
        self.register_rule(rule_invoice_number)
        
        # 规则9: 发票重复检查
        rule_duplicate = FinancialRule(
            code="INVOICE_003",
            name="发票重复报销检查",
            description="同一张发票不能重复报销",
            rule_type=RuleType.HARD,
            category="invoice",
            condition={},
            action="reject",
            priority=32
        )
        rule_duplicate.set_check_function(self._check_duplicate)
        self.register_rule(rule_duplicate)
        
        # 规则10: 连号发票检查
        rule_consecutive = FinancialRule(
            code="INVOICE_004",
            name="连号发票检查",
            description="同一报销单中连号发票数量异常",
            rule_type=RuleType.SOFT,
            category="invoice",
            condition={"max_consecutive": 3},
            action="review",
            priority=33
        )
        rule_consecutive.set_check_function(self._check_consecutive)
        self.register_rule(rule_consecutive)
        
        # ========== 类别规则 ==========
        
        # 规则11: 招待费限额
        rule_entertainment = FinancialRule(
            code="CATEGORY_001",
            name="业务招待费限额检查",
            description="单笔招待费超过1000元需额外审批",
            rule_type=RuleType.SOFT,
            category="category",
            condition={"category": "entertainment", "threshold": 1000},
            action="review",
            priority=40
        )
        rule_entertainment.set_check_function(self._check_entertainment_limit)
        self.register_rule(rule_entertainment)
        
        # 规则12: 差旅费合规性
        rule_travel = FinancialRule(
            code="CATEGORY_002",
            name="差旅费合规性检查",
            description="差旅费需提供出差申请单",
            rule_type=RuleType.SOFT,
            category="category",
            condition={"category": "travel"},
            action="review",
            priority=41
        )
        rule_travel.set_check_function(self._check_travel_compliance)
        self.register_rule(rule_travel)
        
        # ========== OCR质量规则 ==========
        
        # 规则13: OCR置信度检查
        rule_ocr_confidence = FinancialRule(
            code="OCR_001",
            name="OCR识别置信度检查",
            description="OCR识别置信度应高于阈值",
            rule_type=RuleType.SOFT,
            category="quality",
            condition={"min_confidence": settings.OCR_MIN_CONFIDENCE},
            action="review",
            priority=50
        )
        rule_ocr_confidence.set_check_function(self._check_ocr_confidence)
        self.register_rule(rule_ocr_confidence)
        
        # 规则14: 关键字段完整性
        rule_field_complete = FinancialRule(
            code="OCR_002",
            name="关键字段完整性检查",
            description="发票关键字段必须完整",
            rule_type=RuleType.HARD,
            category="quality",
            condition={},
            action="reject",
            priority=51
        )
        rule_field_complete.set_check_function(self._check_field_completeness)
        self.register_rule(rule_field_complete)
    
    # ========== 规则检查函数 ==========
    
    def _check_max_amount(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查单笔金额上限"""
        max_amount = rule.condition.get("max_amount", settings.MAX_SINGLE_AMOUNT)
        total_amount = context.get("total_amount", 0)
        
        passed = total_amount <= max_amount
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"单笔金额{total_amount:.2f}元" + ("超过" if not passed else "符合") + f"上限{max_amount:.2f}元",
            suggestion=None if passed else f"请拆分报销或申请特批",
            field_name="total_amount",
            field_value=str(total_amount)
        )
    
    def _check_daily_amount(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查单日金额上限"""
        max_daily = rule.condition.get("max_daily", settings.MAX_DAILY_AMOUNT)
        daily_total = context.get("daily_total", 0)
        
        passed = daily_total <= max_daily
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"单日累计{daily_total:.2f}元" + ("超过" if not passed else "符合") + f"上限{max_daily:.2f}元",
            suggestion=None if passed else "请分日报销或申请特批",
            field_name="daily_amount",
            field_value=str(daily_total)
        )
    
    def _check_amount_decimal(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查金额小数位"""
        total_amount = context.get("total_amount", 0)
        amount_str = str(total_amount)
        
        # 检查是否最多两位小数
        if '.' in amount_str:
            decimal_places = len(amount_str.split('.')[1])
            passed = decimal_places <= 2
        else:
            passed = True
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message="金额小数位" + ("不符合要求" if not passed else "符合要求"),
            suggestion=None if passed else "请核对金额",
            field_name="total_amount",
            field_value=amount_str
        )
    
    def _check_amount_consistency(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查金额一致性"""
        report_amount = context.get("total_amount", 0)
        invoices = context.get("invoices", [])
        invoice_total = sum(inv.get("total_amount", 0) or inv.get("amount", 0) for inv in invoices)
        
        tolerance = rule.condition.get("tolerance", 0.01)
        passed = abs(report_amount - invoice_total) <= tolerance
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"报销单金额{report_amount:.2f}元与发票合计{invoice_total:.2f}元" + ("不一致" if not passed else "一致"),
            suggestion=None if passed else "请核对金额是否填写正确",
            field_name="total_amount",
            field_value=str(report_amount),
            metadata={"invoice_total": invoice_total}
        )
    
    def _check_deadline(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查报销期限"""
        deadline_days = rule.condition.get("deadline_days", settings.REIMBURSEMENT_DEADLINE_DAYS)
        invoices = context.get("invoices", [])
        submit_date = context.get("submit_date", datetime.now())
        
        violations = []
        for inv in invoices:
            inv_date_str = inv.get("invoice_date")
            if inv_date_str:
                try:
                    if isinstance(inv_date_str, str):
                        inv_date = datetime.fromisoformat(inv_date_str.replace('Z', '+00:00'))
                    else:
                        inv_date = inv_date_str
                    
                    days_diff = (submit_date - inv_date).days
                    if days_diff > deadline_days:
                        violations.append({
                            'invoice_no': inv.get('invoice_number', 'Unknown'),
                            'days': days_diff
                        })
                except:
                    pass
        
        passed = len(violations) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"发现{len(violations)}张发票超过{deadline_days}天报销期限" if violations else "所有发票均在报销期限内",
            suggestion=None if passed else "超期发票需提供说明",
            metadata={"violations": violations}
        )
    
    def _check_date_valid(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查日期有效性"""
        invoices = context.get("invoices", [])
        today = datetime.now()
        
        future_invoices = []
        for inv in invoices:
            inv_date_str = inv.get("invoice_date")
            if inv_date_str:
                try:
                    if isinstance(inv_date_str, str):
                        inv_date = datetime.fromisoformat(inv_date_str.replace('Z', '+00:00'))
                    else:
                        inv_date = inv_date_str
                    
                    if inv_date > today:
                        future_invoices.append(inv.get('invoice_number', 'Unknown'))
                except:
                    pass
        
        passed = len(future_invoices) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"发现{len(future_invoices)}张发票日期为未来日期" if future_invoices else "所有发票日期有效",
            suggestion=None if passed else "请核对发票日期",
            metadata={"future_invoices": future_invoices}
        )
    
    def _check_invoice_code(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查发票代码格式"""
        invoices = context.get("invoices", [])
        invalid_codes = []
        
        for inv in invoices:
            code = inv.get("invoice_code", "")
            if code and not re.match(r'^\d{10,12}$', str(code)):
                invalid_codes.append(inv.get('invoice_number', 'Unknown'))
        
        passed = len(invalid_codes) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"发现{len(invalid_codes)}张发票代码格式异常" if invalid_codes else "所有发票代码格式正确",
            suggestion=None if passed else "请核对发票代码",
            metadata={"invalid_codes": invalid_codes}
        )
    
    def _check_invoice_number(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查发票号码格式"""
        invoices = context.get("invoices", [])
        invalid_numbers = []
        
        for inv in invoices:
            number = inv.get("invoice_number", "")
            if number and not re.match(r'^\d{8,20}$', str(number)):
                invalid_numbers.append(str(number))
        
        passed = len(invalid_numbers) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"发现{len(invalid_numbers)}张发票号码格式异常" if invalid_numbers else "所有发票号码格式正确",
            suggestion=None if passed else "请核对发票号码",
            metadata={"invalid_numbers": invalid_numbers}
        )
    
    def _check_duplicate(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查重复报销"""
        # 这里需要查询数据库检查历史记录
        # 简化实现，实际应查询数据库
        invoices = context.get("invoices", [])
        duplicates = context.get("duplicate_invoices", [])
        
        passed = len(duplicates) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"发现{len(duplicates)}张发票已报销" if duplicates else "无重复报销",
            suggestion=None if passed else "请勿重复报销",
            metadata={"duplicates": duplicates}
        )
    
    def _check_consecutive(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查连号发票"""
        max_consecutive = rule.condition.get("max_consecutive", 3)
        invoices = context.get("invoices", [])
        
        # 提取发票号码
        numbers = []
        for inv in invoices:
            num = inv.get("invoice_number", "")
            if num and num.isdigit():
                numbers.append(int(num))
        
        numbers.sort()
        
        # 检查连号
        consecutive_groups = []
        current_group = []
        
        for i, num in enumerate(numbers):
            if i == 0 or num == numbers[i-1] + 1:
                current_group.append(num)
            else:
                if len(current_group) > 1:
                    consecutive_groups.append(current_group[:])
                current_group = [num]
        
        if len(current_group) > 1:
            consecutive_groups.append(current_group)
        
        # 检查是否有超长的连号组
        long_groups = [g for g in consecutive_groups if len(g) > max_consecutive]
        passed = len(long_groups) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.WARNING if not passed else RuleSeverity.INFO,
            message=f"发现{len(long_groups)}组连号发票(超过{max_consecutive}张)" if long_groups else "无异常连号发票",
            suggestion=None if passed else "请说明连号发票原因",
            metadata={"consecutive_groups": long_groups}
        )
    
    def _check_entertainment_limit(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查招待费限额"""
        threshold = rule.condition.get("threshold", 1000)
        category = context.get("category")
        total_amount = context.get("total_amount", 0)
        
        if category != "entertainment":
            return RuleCheckResult(
                rule_code=rule.code,
                rule_name=rule.name,
                passed=True,
                severity=RuleSeverity.INFO,
                message="非招待费，跳过检查"
            )
        
        passed = total_amount <= threshold
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.WARNING if not passed else RuleSeverity.INFO,
            message=f"招待费{total_amount:.2f}元" + ("超过" if not passed else "符合") + f"限额{threshold}元",
            suggestion=None if passed else "超限额招待费需部门经理审批",
            field_name="total_amount",
            field_value=str(total_amount)
        )
    
    def _check_travel_compliance(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查差旅费合规性"""
        category = context.get("category")
        has_travel_request = context.get("has_travel_request", False)
        
        if category != "travel":
            return RuleCheckResult(
                rule_code=rule.code,
                rule_name=rule.name,
                passed=True,
                severity=RuleSeverity.INFO,
                message="非差旅费，跳过检查"
            )
        
        passed = has_travel_request
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.WARNING if not passed else RuleSeverity.INFO,
            message="已提供出差申请单" if passed else "未提供出差申请单",
            suggestion=None if passed else "请补充出差申请单",
            field_name="travel_request",
            field_value="yes" if has_travel_request else "no"
        )
    
    def _check_ocr_confidence(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查OCR置信度"""
        min_confidence = rule.condition.get("min_confidence", settings.OCR_MIN_CONFIDENCE)
        ocr_confidence = context.get("ocr_confidence", 0)
        
        passed = ocr_confidence >= min_confidence
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.WARNING if not passed else RuleSeverity.INFO,
            message=f"OCR置信度{ocr_confidence:.2f}" + ("低于" if not passed else "符合") + f"阈值{min_confidence}",
            suggestion=None if passed else "建议人工复核识别结果",
            field_name="ocr_confidence",
            field_value=str(ocr_confidence)
        )
    
    def _check_field_completeness(self, rule: FinancialRule, context: Dict) -> RuleCheckResult:
        """检查字段完整性"""
        invoices = context.get("invoices", [])
        missing_fields = context.get("missing_fields", [])
        
        passed = len(missing_fields) == 0
        
        return RuleCheckResult(
            rule_code=rule.code,
            rule_name=rule.name,
            passed=passed,
            severity=RuleSeverity.ERROR if not passed else RuleSeverity.INFO,
            message=f"缺失{len(missing_fields)}个关键字段" if missing_fields else "所有关键字段完整",
            suggestion=None if passed else f"请补充: {', '.join(missing_fields)}",
            metadata={"missing_fields": missing_fields}
        )


# 全局规则引擎实例
_rule_engine: Optional[RuleEngine] = None


def get_rule_engine() -> RuleEngine:
    """获取规则引擎实例"""
    global _rule_engine
    if _rule_engine is None:
        _rule_engine = RuleEngine()
    return _rule_engine

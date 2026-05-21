"""
规则引擎测试
"""
import pytest
from datetime import datetime, timedelta

from app.services.audit.rule_engine import (
    RuleEngine, FinancialRule, RuleCheckResult, 
    RuleSeverity, RuleType, get_rule_engine
)
from app.core.config import settings


class TestRuleEngine:
    """规则引擎测试类"""
    
    @pytest.fixture
    def rule_engine(self):
        """规则引擎fixture"""
        return RuleEngine()
    
    @pytest.fixture
    def sample_context(self):
        """样本上下文"""
        return {
            "total_amount": 5000.00,
            "category": "travel",
            "submit_date": datetime.now(),
            "invoices": [
                {
                    "invoice_code": "011001900211",
                    "invoice_number": "12345678",
                    "invoice_date": (datetime.now() - timedelta(days=10)).isoformat(),
                    "total_amount": 5000.00,
                    "seller_name": "测试公司"
                }
            ],
            "ocr_confidence": 0.95,
            "missing_fields": [],
            "daily_total": 5000.00,
            "has_travel_request": True,
        }
    
    def test_rule_registration(self, rule_engine):
        """测试规则注册"""
        initial_count = len(rule_engine.rules)
        
        new_rule = FinancialRule(
            code="TEST_001",
            name="测试规则",
            description="这是一个测试规则",
            rule_type=RuleType.HARD,
            category="test",
            condition={},
            action="pass"
        )
        
        rule_engine.register_rule(new_rule)
        
        assert len(rule_engine.rules) == initial_count + 1
        assert "TEST_001" in rule_engine.rules
    
    def test_max_amount_rule(self, rule_engine, sample_context):
        """测试单笔金额上限规则"""
        # 正常金额
        result = rule_engine._check_max_amount(
            rule_engine.rules["AMOUNT_001"],
            sample_context
        )
        assert result.passed is True
        
        # 超额金额
        sample_context["total_amount"] = settings.MAX_SINGLE_AMOUNT + 1000
        result = rule_engine._check_max_amount(
            rule_engine.rules["AMOUNT_001"],
            sample_context
        )
        assert result.passed is False
        assert result.severity == RuleSeverity.ERROR
    
    def test_amount_consistency_rule(self, rule_engine, sample_context):
        """测试金额一致性规则"""
        # 一致的金额
        result = rule_engine._check_amount_consistency(
            rule_engine.rules["AMOUNT_004"],
            sample_context
        )
        assert result.passed is True
        
        # 不一致的金额
        sample_context["total_amount"] = 6000.00
        result = rule_engine._check_amount_consistency(
            rule_engine.rules["AMOUNT_004"],
            sample_context
        )
        assert result.passed is False
    
    def test_deadline_rule(self, rule_engine, sample_context):
        """测试报销期限规则"""
        # 正常期限
        result = rule_engine._check_deadline(
            rule_engine.rules["DATE_001"],
            sample_context
        )
        assert result.passed is True
        
        # 超期发票
        sample_context["invoices"][0]["invoice_date"] = (
            datetime.now() - timedelta(days=settings.REIMBURSEMENT_DEADLINE_DAYS + 10)
        ).isoformat()
        result = rule_engine._check_deadline(
            rule_engine.rules["DATE_001"],
            sample_context
        )
        assert result.passed is False
    
    def test_future_date_rule(self, rule_engine, sample_context):
        """测试未来日期规则"""
        # 正常日期
        result = rule_engine._check_date_valid(
            rule_engine.rules["DATE_002"],
            sample_context
        )
        assert result.passed is True
        
        # 未来日期
        sample_context["invoices"][0]["invoice_date"] = (
            datetime.now() + timedelta(days=10)
        ).isoformat()
        result = rule_engine._check_date_valid(
            rule_engine.rules["DATE_002"],
            sample_context
        )
        assert result.passed is False
    
    def test_invoice_code_format(self, rule_engine, sample_context):
        """测试发票代码格式"""
        # 正确格式
        result = rule_engine._check_invoice_code(
            rule_engine.rules["INVOICE_001"],
            sample_context
        )
        assert result.passed is True
        
        # 错误格式
        sample_context["invoices"][0]["invoice_code"] = "ABC123"
        result = rule_engine._check_invoice_code(
            rule_engine.rules["INVOICE_001"],
            sample_context
        )
        assert result.passed is False
    
    def test_consecutive_invoices_rule(self, rule_engine, sample_context):
        """测试连号发票规则"""
        # 添加连号发票
        sample_context["invoices"] = [
            {"invoice_number": "10001"},
            {"invoice_number": "10002"},
            {"invoice_number": "10003"},
            {"invoice_number": "10004"},
            {"invoice_number": "10005"},
        ]
        
        result = rule_engine._check_consecutive(
            rule_engine.rules["INVOICE_004"],
            sample_context
        )
        
        # 超过3张连号应该触发警告
        assert result.passed is False
        assert result.severity == RuleSeverity.WARNING
    
    def test_entertainment_limit_rule(self, rule_engine, sample_context):
        """测试招待费限额规则"""
        # 非招待费
        result = rule_engine._check_entertainment_limit(
            rule_engine.rules["CATEGORY_001"],
            sample_context
        )
        assert result.passed is True
        
        # 招待费未超限
        sample_context["category"] = "entertainment"
        sample_context["total_amount"] = 800
        result = rule_engine._check_entertainment_limit(
            rule_engine.rules["CATEGORY_001"],
            sample_context
        )
        assert result.passed is True
        
        # 招待费超限
        sample_context["total_amount"] = 1500
        result = rule_engine._check_entertainment_limit(
            rule_engine.rules["CATEGORY_001"],
            sample_context
        )
        assert result.passed is False
    
    def test_travel_compliance_rule(self, rule_engine, sample_context):
        """测试差旅费合规规则"""
        # 非差旅费
        result = rule_engine._check_travel_compliance(
            rule_engine.rules["CATEGORY_002"],
            sample_context
        )
        assert result.passed is True
        
        # 差旅费有申请单
        sample_context["category"] = "travel"
        sample_context["has_travel_request"] = True
        result = rule_engine._check_travel_compliance(
            rule_engine.rules["CATEGORY_002"],
            sample_context
        )
        assert result.passed is True
        
        # 差旅费无申请单
        sample_context["has_travel_request"] = False
        result = rule_engine._check_travel_compliance(
            rule_engine.rules["CATEGORY_002"],
            sample_context
        )
        assert result.passed is False
    
    def test_ocr_confidence_rule(self, rule_engine, sample_context):
        """测试OCR置信度规则"""
        # 高置信度
        result = rule_engine._check_ocr_confidence(
            rule_engine.rules["OCR_001"],
            sample_context
        )
        assert result.passed is True
        
        # 低置信度
        sample_context["ocr_confidence"] = 0.5
        result = rule_engine._check_ocr_confidence(
            rule_engine.rules["OCR_001"],
            sample_context
        )
        assert result.passed is False
    
    def test_full_evaluation(self, rule_engine, sample_context):
        """测试完整规则评估"""
        results = rule_engine.evaluate(sample_context)
        
        # 验证结果结构
        assert isinstance(results, list)
        assert len(results) > 0
        
        for result in results:
            assert isinstance(result, RuleCheckResult)
            assert result.rule_code is not None
            assert result.rule_name is not None
            assert isinstance(result.passed, bool)


class TestRulePriority:
    """规则优先级测试"""
    
    def test_rule_priority_order(self):
        """测试规则优先级排序"""
        engine = RuleEngine()
        
        # 获取所有规则
        rules = engine.get_rules()
        
        # 验证按优先级排序
        priorities = [r.priority for r in rules]
        assert priorities == sorted(priorities)
    
    def test_category_filter(self):
        """测试类别过滤"""
        engine = RuleEngine()
        
        amount_rules = engine.get_rules(category="amount")
        for rule in amount_rules:
            assert rule.category == "amount"


class TestRuleEdgeCases:
    """规则边界情况测试"""
    
    def test_empty_context(self, rule_engine):
        """测试空上下文"""
        context = {}
        
        # 应该能处理空上下文而不崩溃
        results = rule_engine.evaluate(context)
        assert isinstance(results, list)
    
    def test_missing_fields(self, rule_engine):
        """测试缺失字段"""
        context = {
            "total_amount": None,
            "invoices": [],
        }
        
        results = rule_engine.evaluate(context)
        assert isinstance(results, list)
    
    def test_invalid_data_types(self, rule_engine):
        """测试无效数据类型"""
        context = {
            "total_amount": "invalid",
            "submit_date": "not a date",
        }
        
        # 应该能处理无效数据而不崩溃
        results = rule_engine.evaluate(context)
        assert isinstance(results, list)

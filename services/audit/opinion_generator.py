"""
审核意见生成服务 - 自动生成详细、规范的审核意见
"""
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

from app.core.config import settings
from app.core.logging import get_logger
from app.models.base import IssueType, AuditResult

logger = get_logger(__name__)


@dataclass
class AuditOpinion:
    """审核意见"""
    opinion_id: str
    issue_type: IssueType
    severity: str  # error/warning/info
    title: str
    description: str
    suggestion: str
    rule_reference: Optional[str] = None
    field_name: Optional[str] = None
    field_value: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


class OpinionGenerator:
    """审核意见生成器"""
    
    # 问题类型到标题的映射
    ISSUE_TITLES = {
        IssueType.AMOUNT_ERROR: {
            "amount_mismatch": "报销金额与发票金额不一致",
            "amount_limit": "报销金额超出限额",
            "decimal_error": "金额小数位错误",
            "negative_amount": "金额不能为负数",
            "default": "金额信息有误"
        },
        IssueType.DATE_ERROR: {
            "future_date": "发票日期为未来日期",
            "expired": "发票超过报销期限",
            "invalid_date": "日期格式无效",
            "default": "日期信息有误"
        },
        IssueType.INVOICE_INVALID: {
            "verification_failed": "发票真伪验证失败",
            "invalid_code": "发票代码格式错误",
            "invalid_number": "发票号码格式错误",
            "default": "发票信息无效"
        },
        IssueType.DUPLICATE: {
            "duplicate_invoice": "发票重复报销",
            "default": "存在重复报销"
        },
        IssueType.MISSING_INFO: {
            "missing_invoice_code": "缺少发票代码",
            "missing_invoice_number": "缺少发票号码",
            "missing_date": "缺少开票日期",
            "missing_amount": "缺少金额信息",
            "missing_seller": "缺少销售方信息",
            "default": "信息不完整"
        },
        IssueType.POLICY_VIOLATION: {
            "category_limit": "超出类别限额",
            "deadline_violation": "违反报销期限规定",
            "default": "违反财务制度"
        },
        IssueType.APPROVAL_INCOMPLETE: {
            "missing_manager_approval": "缺少部门经理审批",
            "missing_cfo_approval": "缺少财务总监审批",
            "missing_travel_request": "缺少出差申请单",
            "default": "审批流程不完整"
        },
        IssueType.OCR_LOW_CONFIDENCE: {
            "low_confidence": "OCR识别置信度低",
            "unrecognizable": "无法识别发票内容",
            "default": "识别质量不佳"
        },
        IssueType.ANOMALY_DETECTED: {
            "consecutive_invoices": "存在连号发票",
            "same_seller": "同一销售方发票过多",
            "unusual_amount": "金额异常",
            "high_frequency": "报销频率异常",
            "default": "检测到异常模式"
        }
    }
    
    # 规则引用说明
    RULE_REFERENCES = {
        "AMOUNT_001": "《财务报销制度》第三章第二节：单笔报销金额不得超过限额",
        "AMOUNT_002": "《财务报销制度》第三章第二节：单日累计报销金额限制",
        "AMOUNT_003": "《会计基础工作规范》：金额应保留两位小数",
        "AMOUNT_004": "《财务报销制度》第四章：报销金额应与发票一致",
        "DATE_001": "《财务报销制度》第三章第一节：发票开具后90天内报销",
        "DATE_002": "《会计法》：禁止报销未来日期的发票",
        "INVOICE_001": "《发票管理办法》：发票代码应为10-12位数字",
        "INVOICE_002": "《发票管理办法》：发票号码应为8-20位数字",
        "INVOICE_003": "《财务报销制度》第五章：禁止重复报销",
        "INVOICE_004": "《财务报销制度》第五章：连号发票需说明原因",
        "CATEGORY_001": "《业务招待费管理办法》：招待费限额规定",
        "CATEGORY_002": "《差旅费管理办法》：差旅费报销规定",
        "OCR_001": "《系统操作规范》：低置信度识别需人工复核",
        "OCR_002": "《财务报销制度》：发票关键信息必须完整",
    }
    
    def __init__(self):
        self.llm_client = None
    
    def generate_opinions(
        self,
        check_results: List[Dict[str, Any]],
        extracted_data: Dict[str, Any],
        audit_result: AuditResult
    ) -> List[AuditOpinion]:
        """
        生成审核意见
        
        Args:
            check_results: 检查结果列表
            extracted_data: 提取的数据
            audit_result: 审核结果
            
        Returns:
            审核意见列表
        """
        opinions = []
        
        for check in check_results:
            if check.get("status") in ["failed", "warning", "error"]:
                issues = check.get("details", {}).get("issues", []) or \
                        check.get("details", {}).get("anomalies", []) or []
                
                for issue in issues:
                    opinion = self._create_opinion(
                        issue_type=self._map_to_issue_type(issue.get("type", "")),
                        issue_data=issue,
                        check_name=check.get("check_name", ""),
                        extracted_data=extracted_data
                    )
                    opinions.append(opinion)
        
        # 如果没有问题但置信度低，添加提示
        if not opinions and extracted_data.get("confidence", 1.0) < 0.8:
            opinions.append(self._create_low_confidence_opinion(extracted_data))
        
        return opinions
    
    def _create_opinion(
        self,
        issue_type: IssueType,
        issue_data: Dict[str, Any],
        check_name: str,
        extracted_data: Dict[str, Any]
    ) -> AuditOpinion:
        """创建单个审核意见"""
        issue_subtype = issue_data.get("type", "default")
        
        # 获取标题
        titles = self.ISSUE_TITLES.get(issue_type, {})
        title = titles.get(issue_subtype, titles.get("default", "审核发现问题"))
        
        # 生成描述
        description = self._generate_description(issue_type, issue_data, check_name)
        
        # 生成建议
        suggestion = self._generate_suggestion(issue_type, issue_data)
        
        # 获取规则引用
        rule_ref = self._get_rule_reference(issue_type, issue_data)
        
        # 确定严重程度
        severity = self._determine_severity(issue_type, issue_data)
        
        return AuditOpinion(
            opinion_id=f"OP-{datetime.now().strftime('%Y%m%d%H%M%S')}-{len(extracted_data)}",
            issue_type=issue_type,
            severity=severity,
            title=title,
            description=description,
            suggestion=suggestion,
            rule_reference=rule_ref,
            field_name=issue_data.get("field_name"),
            field_value=str(issue_data.get("field_value", "")) if issue_data.get("field_value") else None
        )
    
    def _create_low_confidence_opinion(self, extracted_data: Dict) -> AuditOpinion:
        """创建低置信度提示意见"""
        confidence = extracted_data.get("confidence", 0)
        
        return AuditOpinion(
            opinion_id=f"OP-{datetime.now().strftime('%Y%m%d%H%M%S')}-CONF",
            issue_type=IssueType.OCR_LOW_CONFIDENCE,
            severity="info",
            title="识别结果置信度较低",
            description=f"系统自动识别的置信度为{confidence:.1%}，建议人工核对关键信息。",
            suggestion="请仔细核对发票代码、发票号码、金额、日期等关键信息是否正确。",
            rule_reference="《系统操作规范》：低置信度识别需人工复核",
            field_name="ocr_confidence",
            field_value=f"{confidence:.2f}"
        )
    
    def _map_to_issue_type(self, issue_type_str: str) -> IssueType:
        """映射问题类型字符串到枚举"""
        mapping = {
            "amount_mismatch": IssueType.AMOUNT_ERROR,
            "amount_limit": IssueType.AMOUNT_ERROR,
            "decimal_error": IssueType.AMOUNT_ERROR,
            "negative_amount": IssueType.AMOUNT_ERROR,
            "future_date": IssueType.DATE_ERROR,
            "expired": IssueType.DATE_ERROR,
            "invalid_date": IssueType.DATE_ERROR,
            "verification_failed": IssueType.INVOICE_INVALID,
            "invalid_code": IssueType.INVOICE_INVALID,
            "invalid_number": IssueType.INVOICE_INVALID,
            "duplicate_invoice": IssueType.DUPLICATE,
            "missing_invoice_code": IssueType.MISSING_INFO,
            "missing_invoice_number": IssueType.MISSING_INFO,
            "missing_date": IssueType.MISSING_INFO,
            "missing_amount": IssueType.MISSING_INFO,
            "missing_seller": IssueType.MISSING_INFO,
            "missing_fields": IssueType.MISSING_INFO,
            "category_limit": IssueType.POLICY_VIOLATION,
            "deadline_violation": IssueType.POLICY_VIOLATION,
            "missing_manager_approval": IssueType.APPROVAL_INCOMPLETE,
            "missing_cfo_approval": IssueType.APPROVAL_INCOMPLETE,
            "missing_travel_request": IssueType.APPROVAL_INCOMPLETE,
            "low_confidence": IssueType.OCR_LOW_CONFIDENCE,
            "consecutive_invoices": IssueType.ANOMALY_DETECTED,
            "same_seller": IssueType.ANOMALY_DETECTED,
            "unusual_amount": IssueType.ANOMALY_DETECTED,
            "high_frequency": IssueType.ANOMALY_DETECTED,
        }
        
        return mapping.get(issue_type_str, IssueType.MISSING_INFO)
    
    def _generate_description(
        self,
        issue_type: IssueType,
        issue_data: Dict[str, Any],
        check_name: str
    ) -> str:
        """生成问题描述"""
        message = issue_data.get("message", "")
        
        # 根据问题类型增强描述
        if issue_type == IssueType.AMOUNT_ERROR:
            return f"金额检查发现问题：{message}。请核对报销金额与发票金额是否一致。"
        
        elif issue_type == IssueType.DATE_ERROR:
            return f"日期检查发现问题：{message}。请核对发票日期是否符合报销规定。"
        
        elif issue_type == IssueType.INVOICE_INVALID:
            return f"发票验证发现问题：{message}。请确认发票真实有效。"
        
        elif issue_type == IssueType.DUPLICATE:
            return f"重复报销检查发现问题：{message}。同一张发票不能重复报销。"
        
        elif issue_type == IssueType.MISSING_INFO:
            return f"信息完整性检查发现问题：{message}。请补充缺失的信息。"
        
        elif issue_type == IssueType.POLICY_VIOLATION:
            return f"政策合规检查发现问题：{message}。请遵守相关财务制度。"
        
        elif issue_type == IssueType.APPROVAL_INCOMPLETE:
            return f"审批流程检查发现问题：{message}。请完善审批流程。"
        
        elif issue_type == IssueType.OCR_LOW_CONFIDENCE:
            return f"识别质量检查发现问题：{message}。建议人工复核。"
        
        elif issue_type == IssueType.ANOMALY_DETECTED:
            return f"异常模式检测发现问题：{message}。请说明相关情况。"
        
        return message
    
    def _generate_suggestion(
        self,
        issue_type: IssueType,
        issue_data: Dict[str, Any]
    ) -> str:
        """生成整改建议"""
        suggestions = {
            IssueType.AMOUNT_ERROR: [
                "请核对并修正报销金额，确保与发票金额一致",
                "如金额较大需要拆分报销，请分单提交",
                "请检查是否包含不应报销的项目"
            ],
            IssueType.DATE_ERROR: [
                "请更换在报销期限内的发票",
                "如超期报销，请提供书面说明并经部门经理审批",
                "请核对发票日期是否正确"
            ],
            IssueType.INVOICE_INVALID: [
                "请提供真实有效的发票",
                "请核对发票代码和号码是否正确",
                "如发票有问题，请联系销售方重新开具"
            ],
            IssueType.DUPLICATE: [
                "请删除重复的发票",
                "如确需报销，请说明原因并提供证明材料"
            ],
            IssueType.MISSING_INFO: [
                "请补充完整发票信息",
                "如OCR识别不全，请手动填写缺失信息",
                "请确保上传的发票图片清晰可辨"
            ],
            IssueType.POLICY_VIOLATION: [
                "请遵守公司财务制度相关规定",
                "如确有需要，请申请特批",
                "请咨询财务部门了解具体政策"
            ],
            IssueType.APPROVAL_INCOMPLETE: [
                "请补充完整的审批签字",
                "请按金额级别获得相应领导审批",
                "请提供相关的事前审批单据"
            ],
            IssueType.OCR_LOW_CONFIDENCE: [
                "请上传更清晰的发票图片",
                "请手动核对并修正识别结果",
                "如识别困难，可联系财务协助处理"
            ],
            IssueType.ANOMALY_DETECTED: [
                "请说明异常情况的合理原因",
                "请提供相关的证明材料",
                "如属正常业务，请详细说明情况"
            ]
        }
        
        issue_suggestions = suggestions.get(issue_type, ["请根据具体问题进行处理"])
        return "；".join(issue_suggestions)
    
    def _get_rule_reference(
        self,
        issue_type: IssueType,
        issue_data: Dict[str, Any]
    ) -> Optional[str]:
        """获取规则引用"""
        # 尝试从issue_data中获取规则代码
        rule_code = issue_data.get("rule_code", "")
        
        if rule_code and rule_code in self.RULE_REFERENCES:
            return self.RULE_REFERENCES[rule_code]
        
        # 根据问题类型返回通用引用
        type_references = {
            IssueType.AMOUNT_ERROR: "《财务报销制度》第三章：报销金额规定",
            IssueType.DATE_ERROR: "《财务报销制度》第三章：报销期限规定",
            IssueType.INVOICE_INVALID: "《发票管理办法》相关规定",
            IssueType.DUPLICATE: "《财务报销制度》第五章：禁止重复报销",
            IssueType.MISSING_INFO: "《财务报销制度》第二章：报销单据要求",
            IssueType.POLICY_VIOLATION: "《财务报销制度》相关规定",
            IssueType.APPROVAL_INCOMPLETE: "《财务报销制度》第四章：审批流程规定",
            IssueType.OCR_LOW_CONFIDENCE: "《系统操作规范》识别质量要求",
            IssueType.ANOMALY_DETECTED: "《财务内控管理办法》异常处理规定",
        }
        
        return type_references.get(issue_type)
    
    def _determine_severity(
        self,
        issue_type: IssueType,
        issue_data: Dict[str, Any]
    ) -> str:
        """确定严重程度"""
        # 硬性违规
        hard_violations = [
            IssueType.AMOUNT_ERROR,
            IssueType.DATE_ERROR,
            IssueType.INVOICE_INVALID,
            IssueType.DUPLICATE,
        ]
        
        if issue_type in hard_violations:
            return "error"
        
        # 审批类问题
        if issue_type == IssueType.APPROVAL_INCOMPLETE:
            return "error"
        
        # 异常检测
        if issue_type == IssueType.ANOMALY_DETECTED:
            return "warning"
        
        # 信息缺失
        if issue_type == IssueType.MISSING_INFO:
            return "warning"
        
        # OCR问题
        if issue_type == IssueType.OCR_LOW_CONFIDENCE:
            return "info"
        
        return "warning"
    
    def generate_summary(
        self,
        opinions: List[AuditOpinion],
        audit_result: AuditResult
    ) -> str:
        """生成审核总结"""
        error_count = sum(1 for o in opinions if o.severity == "error")
        warning_count = sum(1 for o in opinions if o.severity == "warning")
        info_count = sum(1 for o in opinions if o.severity == "info")
        
        if audit_result == AuditResult.PASSED:
            return f"审核通过。共发现{warning_count}个提示，{info_count}个建议，请留意。"
        
        elif audit_result == AuditResult.NEED_REVIEW:
            return f"需要人工复核。发现{error_count}个问题，{warning_count}个警告，请根据审核意见处理。"
        
        else:  # REJECTED
            return f"审核不通过。发现{error_count}个错误，{warning_count}个警告，请根据审核意见修改后重新提交。"
    
    def format_opinions_for_display(
        self,
        opinions: List[AuditOpinion]
    ) -> List[Dict[str, Any]]:
        """格式化审核意见用于展示"""
        return [
            {
                "id": op.opinion_id,
                "type": op.issue_type.value,
                "severity": op.severity,
                "severity_label": self._get_severity_label(op.severity),
                "title": op.title,
                "description": op.description,
                "suggestion": op.suggestion,
                "rule_reference": op.rule_reference,
                "field_name": op.field_name,
                "field_value": op.field_value,
            }
            for op in opinions
        ]
    
    def _get_severity_label(self, severity: str) -> str:
        """获取严重程度标签"""
        labels = {
            "error": "错误",
            "warning": "警告",
            "info": "提示"
        }
        return labels.get(severity, "提示")
    
    async def generate_with_llm(
        self,
        check_results: List[Dict[str, Any]],
        extracted_data: Dict[str, Any]
    ) -> List[AuditOpinion]:
        """
        使用LLM生成审核意见 (高级功能)
        
        Args:
            check_results: 检查结果
            extracted_data: 提取的数据
            
        Returns:
            审核意见列表
        """
        # 这里可以实现LLM增强的审核意见生成
        # 简化实现，直接使用规则生成
        return self.generate_opinions(
            check_results, 
            extracted_data, 
            AuditResult.NEED_REVIEW
        )


# 全局生成器实例
_generator: Optional[OpinionGenerator] = None


def get_opinion_generator() -> OpinionGenerator:
    """获取审核意见生成器实例"""
    global _generator
    if _generator is None:
        _generator = OpinionGenerator()
    return _generator

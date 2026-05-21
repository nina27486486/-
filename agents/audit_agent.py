"""
智能审核Agent - 长链推理核心实现
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import uuid

from app.core.config import settings
from app.core.logging import get_logger
from app.models.base import AuditResult, ExpenseStatus
from app.services.ocr.ocr_engine import (
    OCREngine, InvoiceOCRData, get_ocr_engine
)
from app.services.nlp.extraction_service import (
    NLPExtractionService, ExtractedInfo, get_nlp_service
)
from app.services.audit.compliance_checker import (
    ComplianceChecker, ComplianceCheckResult, get_compliance_checker
)
from app.services.audit.opinion_generator import (
    OpinionGenerator, AuditOpinion, get_opinion_generator
)

logger = get_logger(__name__)


class AgentState(str, Enum):
    """Agent状态"""
    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class AuditContext:
    """审核上下文"""
    expense_id: int
    report_no: str
    user_id: int
    file_paths: List[str]
    submit_time: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AuditStep:
    """审核步骤"""
    step_name: str
    step_order: int
    status: str  # pending/running/completed/failed
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    result: Any = None
    error: Optional[str] = None


@dataclass
class AuditAgentResult:
    """Agent审核结果"""
    expense_id: int
    report_no: str
    result: AuditResult
    risk_score: float
    confidence: float
    processing_time_ms: int
    steps: List[AuditStep]
    extracted_data: Dict[str, Any]
    check_results: List[Dict[str, Any]]
    opinions: List[AuditOpinion]
    summary: str
    timestamp: datetime = field(default_factory=datetime.now)


class AuditAgent:
    """
    智能审核Agent
    
    采用长链推理技术，按步骤执行审核流程：
    1. 文档预处理
    2. OCR识别
    3. NLP信息提取
    4. 合规检查
    5. 异常检测
    6. 意见生成
    7. 决策输出
    """
    
    def __init__(self):
        self.ocr_engine = get_ocr_engine()
        self.nlp_service = get_nlp_service()
        self.compliance_checker = get_compliance_checker()
        self.opinion_generator = get_opinion_generator()
        self.state = AgentState.IDLE
        self.current_task: Optional[str] = None
    
    async def audit(
        self,
        context: AuditContext
    ) -> AuditAgentResult:
        """
        执行智能审核
        
        Args:
            context: 审核上下文
            
        Returns:
            AuditAgentResult: 审核结果
        """
        import time
        start_time = time.time()
        
        self.state = AgentState.PROCESSING
        self.current_task = context.report_no
        
        steps: List[AuditStep] = []
        
        try:
            # Step 1: 文档预处理
            step1 = await self._step_preprocess(context)
            steps.append(step1)
            
            # Step 2: OCR识别
            step2 = await self._step_ocr_recognition(context)
            steps.append(step2)
            
            if step2.status == "failed":
                raise Exception(f"OCR识别失败: {step2.error}")
            
            ocr_results = step2.result
            
            # Step 3: NLP信息提取
            step3 = await self._step_nlp_extraction(ocr_results)
            steps.append(step3)
            
            if step3.status == "failed":
                raise Exception(f"信息提取失败: {step3.error}")
            
            extracted_info = step3.result
            
            # Step 4: 合规检查
            step4 = await self._step_compliance_check(context, extracted_info)
            steps.append(step4)
            
            compliance_result = step4.result
            
            # Step 5: 异常检测
            step5 = await self._step_anomaly_detection(context, extracted_info)
            steps.append(step5)
            
            # Step 6: 意见生成
            step6 = await self._step_opinion_generation(
                compliance_result, extracted_info
            )
            steps.append(step6)
            
            opinions = step6.result
            
            # Step 7: 决策输出
            step7 = await self._step_decision(
                compliance_result, extracted_info, opinions
            )
            steps.append(step7)
            
            final_result = step7.result
            
            # 构建最终结果
            result = AuditAgentResult(
                expense_id=context.expense_id,
                report_no=context.report_no,
                result=final_result["result"],
                risk_score=final_result["risk_score"],
                confidence=final_result["confidence"],
                processing_time_ms=int((time.time() - start_time) * 1000),
                steps=steps,
                extracted_data=self._extracted_info_to_dict(extracted_info),
                check_results=self._compliance_to_dict_list(compliance_result),
                opinions=opinions,
                summary=self.opinion_generator.generate_summary(
                    opinions, final_result["result"]
                )
            )
            
            self.state = AgentState.COMPLETED
            
            logger.info(
                f"Audit completed for {context.report_no}: "
                f"result={result.result.value}, "
                f"risk={result.risk_score:.2f}, "
                f"time={result.processing_time_ms}ms"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Audit failed for {context.report_no}: {e}")
            self.state = AgentState.ERROR
            
            # 返回错误结果
            return AuditAgentResult(
                expense_id=context.expense_id,
                report_no=context.report_no,
                result=AuditResult.NEED_REVIEW,
                risk_score=0.5,
                confidence=0.0,
                processing_time_ms=int((time.time() - start_time) * 1000),
                steps=steps,
                extracted_data={},
                check_results=[],
                opinions=[],
                summary=f"审核过程出错: {str(e)}，请人工处理。"
            )
        
        finally:
            self.current_task = None
    
    async def _step_preprocess(self, context: AuditContext) -> AuditStep:
        """步骤1: 文档预处理"""
        step = AuditStep(
            step_name="文档预处理",
            step_order=1,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 验证文件存在性和格式
            valid_files = []
            for file_path in context.file_paths:
                # 这里可以添加文件格式转换、压缩等预处理
                valid_files.append(file_path)
            
            step.status = "completed"
            step.result = {"valid_files": valid_files, "count": len(valid_files)}
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_ocr_recognition(
        self, 
        context: AuditContext
    ) -> AuditStep:
        """步骤2: OCR识别"""
        step = AuditStep(
            step_name="OCR识别",
            step_order=2,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 执行OCR识别
            ocr_results = []
            
            for file_path in context.file_paths:
                # 在线程池中执行OCR（避免阻塞事件循环）
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(
                    None, self.ocr_engine.recognize, file_path
                )
                ocr_results.append(result)
            
            step.status = "completed"
            step.result = ocr_results
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_nlp_extraction(
        self, 
        ocr_results: List[InvoiceOCRData]
    ) -> AuditStep:
        """步骤3: NLP信息提取"""
        step = AuditStep(
            step_name="信息提取",
            step_order=3,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 从OCR结果中提取结构化信息
            extracted_info = self.nlp_service.extract_from_multiple(ocr_results)
            
            # 验证提取结果
            is_valid, errors = self.nlp_service.validate_extracted_info(extracted_info)
            
            step.status = "completed"
            step.result = extracted_info
            
            if not is_valid:
                step.result = extracted_info
                # 记录警告但不失败
                logger.warning(f"Extraction validation warnings: {errors}")
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_compliance_check(
        self,
        context: AuditContext,
        extracted_info: ExtractedInfo
    ) -> AuditStep:
        """步骤4: 合规检查"""
        step = AuditStep(
            step_name="合规检查",
            step_order=4,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 构建检查数据
            expense_data = {
                "total_amount": extracted_info.report_info.get("total_amount", 0),
                "category": extracted_info.report_info.get("category"),
                "submit_date": context.submit_time,
            }
            
            invoice_data = extracted_info.invoices
            
            ocr_data = {
                "confidence": extracted_info.confidence,
                "missing_fields": extracted_info.missing_fields,
            }
            
            # 执行合规检查
            result = await self.compliance_checker.check(
                context.expense_id,
                expense_data,
                invoice_data,
                ocr_data
            )
            
            step.status = "completed"
            step.result = result
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_anomaly_detection(
        self,
        context: AuditContext,
        extracted_info: ExtractedInfo
    ) -> AuditStep:
        """步骤5: 异常检测"""
        step = AuditStep(
            step_name="异常检测",
            step_order=5,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 执行异常检测
            anomalies = []
            
            # 1. 金额异常
            total_amount = extracted_info.report_info.get("total_amount", 0)
            if total_amount > 50000:
                anomalies.append({
                    "type": "high_amount",
                    "message": f"大额报销: {total_amount:.2f}元",
                    "severity": "warning"
                })
            
            # 2. 频率异常 (简化实现)
            # 实际应查询用户历史记录
            
            # 3. 模式异常
            if len(extracted_info.invoices) > 10:
                anomalies.append({
                    "type": "many_invoices",
                    "message": f"发票数量较多: {len(extracted_info.invoices)}张",
                    "severity": "info"
                })
            
            step.status = "completed"
            step.result = {"anomalies": anomalies, "count": len(anomalies)}
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_opinion_generation(
        self,
        compliance_result: ComplianceCheckResult,
        extracted_info: ExtractedInfo
    ) -> AuditStep:
        """步骤6: 意见生成"""
        step = AuditStep(
            step_name="意见生成",
            step_order=6,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 转换检查结果
            check_results = []
            for check in compliance_result.checks:
                check_results.append({
                    "check_name": check.check_name,
                    "status": check.status.value if hasattr(check.status, 'value') else str(check.status),
                    "details": check.details
                })
            
            # 提取数据
            extracted_data = self._extracted_info_to_dict(extracted_info)
            
            # 生成意见
            opinions = self.opinion_generator.generate_opinions(
                check_results,
                extracted_data,
                compliance_result.overall_result
            )
            
            step.status = "completed"
            step.result = opinions
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    async def _step_decision(
        self,
        compliance_result: ComplianceCheckResult,
        extracted_info: ExtractedInfo,
        opinions: List[AuditOpinion]
    ) -> AuditStep:
        """步骤7: 决策输出"""
        step = AuditStep(
            step_name="决策输出",
            step_order=7,
            status="running",
            start_time=datetime.now()
        )
        
        try:
            # 基于合规检查结果和置信度做决策
            base_result = compliance_result.overall_result
            confidence = compliance_result.confidence
            risk_score = compliance_result.risk_score
            
            # 决策逻辑
            final_result = base_result
            
            # 如果置信度低，降级为人工复核
            if confidence < settings.AUDIT_MANUAL_REVIEW_THRESHOLD:
                if final_result == AuditResult.PASSED:
                    final_result = AuditResult.NEED_REVIEW
            
            # 如果风险分高，降级为人工复核或拒绝
            if risk_score > 0.7:
                if final_result == AuditResult.PASSED:
                    final_result = AuditResult.NEED_REVIEW
            
            # 自动通过阈值
            if (final_result == AuditResult.PASSED and 
                confidence >= settings.AUDIT_AUTO_PASS_THRESHOLD and
                risk_score < 0.3):
                # 可以自动通过
                pass
            
            step.status = "completed"
            step.result = {
                "result": final_result,
                "risk_score": risk_score,
                "confidence": confidence,
                "auto_decision": final_result == AuditResult.PASSED
            }
            
        except Exception as e:
            step.status = "failed"
            step.error = str(e)
        
        step.end_time = datetime.now()
        return step
    
    def _extracted_info_to_dict(self, info: ExtractedInfo) -> Dict[str, Any]:
        """转换提取信息为字典"""
        return {
            "report_info": info.report_info,
            "invoices": info.invoices,
            "confidence": info.confidence,
            "missing_fields": info.missing_fields,
            "raw_ocr_data": info.raw_ocr_data[:10] if info.raw_ocr_data else [],  # 限制大小
        }
    
    def _compliance_to_dict_list(
        self, 
        result: ComplianceCheckResult
    ) -> List[Dict[str, Any]]:
        """转换合规检查结果为字典列表"""
        return [
            {
                "check_name": check.check_name,
                "check_type": check.check_type,
                "status": check.status.value if hasattr(check.status, 'value') else str(check.status),
                "message": check.message,
                "details": check.details,
                "duration_ms": check.duration_ms
            }
            for check in result.checks
        ]
    
    def get_status(self) -> Dict[str, Any]:
        """获取Agent状态"""
        return {
            "state": self.state.value,
            "current_task": self.current_task,
            "is_busy": self.state == AgentState.PROCESSING
        }


# 全局Agent实例
_audit_agent: Optional[AuditAgent] = None


def get_audit_agent() -> AuditAgent:
    """获取审核Agent实例"""
    global _audit_agent
    if _audit_agent is None:
        _audit_agent = AuditAgent()
    return _audit_agent

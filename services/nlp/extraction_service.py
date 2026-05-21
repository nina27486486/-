"""
NLP信息抽取服务 - 从OCR结果中提取结构化信息
"""
import re
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import json

from app.core.config import settings
from app.core.logging import get_logger
from app.services.ocr.ocr_engine import InvoiceOCRData, OCRResult

logger = get_logger(__name__)


class ExtractedInfo:
    """提取的信息结构"""
    def __init__(self):
        # 报销单信息
        self.report_info: Dict[str, Any] = {}
        # 发票信息列表
        self.invoices: List[Dict[str, Any]] = []
        # 提取置信度
        self.confidence: float = 0.0
        # 缺失字段
        self.missing_fields: List[str] = []
        # 原始OCR数据
        self.raw_ocr_data: List[Dict] = []


class NLPExtractionService:
    """NLP信息抽取服务"""
    
    # 费用类别关键词映射
    CATEGORY_KEYWORDS = {
        'travel': ['差旅', '出差', '交通', '机票', '火车', '酒店', '住宿'],
        'entertainment': ['招待', '宴请', '餐饮', '餐费', '客户'],
        'office': ['办公', '文具', '耗材', '打印', '复印'],
        'communication': ['通讯', '电话', '网络', '宽带', '手机'],
        'transport': ['打车', '出租车', '网约车', '滴滴', '地铁', '公交'],
        'training': ['培训', '学习', '课程', '教育'],
        'meeting': ['会议', '会场', '会务'],
        'marketing': ['推广', '广告', '宣传', '市场'],
    }
    
    # 部门关键词映射
    DEPARTMENT_KEYWORDS = {
        '技术部': ['技术', '研发', '开发', '工程', 'RD', 'Tech'],
        '销售部': ['销售', '业务', '商务', 'Sales'],
        '市场部': ['市场', '营销', '推广', 'Marketing'],
        '财务部': ['财务', '会计', 'Finance'],
        '人事部': ['人事', 'HR', '人力资源', '行政'],
        '运营部': ['运营', 'Operation'],
    }
    
    def __init__(self):
        self.llm_client = None
        self._initialized = False
    
    def initialize(self):
        """初始化NLP服务"""
        if self._initialized:
            return
        
        # 初始化LLM客户端 (如果有配置)
        if settings.LLM_API_URL:
            try:
                import httpx
                self.llm_client = httpx.AsyncClient(
                    base_url=settings.LLM_API_URL,
                    timeout=30.0
                )
                logger.info("LLM client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize LLM client: {e}")
        
        self._initialized = True
        logger.info("NLP extraction service initialized")
    
    def extract_from_ocr(self, ocr_data: InvoiceOCRData, raw_texts: List[str] = None) -> ExtractedInfo:
        """
        从OCR结果中提取结构化信息
        
        Args:
            ocr_data: OCR识别结果
            raw_texts: 原始文本列表
            
        Returns:
            ExtractedInfo: 提取的信息
        """
        result = ExtractedInfo()
        
        try:
            # 提取发票信息
            invoice_info = self._extract_invoice_details(ocr_data)
            result.invoices.append(invoice_info)
            
            # 推断报销类别
            category = self._infer_category(ocr_data)
            
            # 构建报销单信息
            result.report_info = {
                'category': category,
                'total_amount': ocr_data.total_amount or ocr_data.amount or 0.0,
                'description': self._generate_description(ocr_data),
                'invoice_count': 1,
            }
            
            # 计算置信度
            result.confidence = ocr_data.overall_confidence
            
            # 检查缺失字段
            result.missing_fields = self._check_missing_fields(ocr_data)
            
            # 保存原始数据
            result.raw_ocr_data = [
                {
                    'text': item.text,
                    'confidence': item.confidence,
                    'bbox': item.bbox
                }
                for item in ocr_data.raw_texts
            ]
            
        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            result.confidence = 0.0
        
        return result
    
    def _extract_invoice_details(self, ocr_data: InvoiceOCRData) -> Dict[str, Any]:
        """提取发票详细信息"""
        return {
            'invoice_type': ocr_data.invoice_type or 'other',
            'invoice_code': ocr_data.invoice_code,
            'invoice_number': ocr_data.invoice_number,
            'invoice_date': ocr_data.invoice_date.isoformat() if ocr_data.invoice_date else None,
            'amount': ocr_data.amount,
            'tax_amount': ocr_data.tax_amount,
            'total_amount': ocr_data.total_amount,
            'seller_name': ocr_data.seller_name,
            'seller_tax_id': ocr_data.seller_tax_id,
            'buyer_name': ocr_data.buyer_name,
            'buyer_tax_id': ocr_data.buyer_tax_id,
            'items': ocr_data.items,
            'ocr_confidence': ocr_data.overall_confidence,
        }
    
    def _infer_category(self, ocr_data: InvoiceOCRData) -> str:
        """推断费用类别"""
        # 合并所有文本
        all_text = ' '.join([
            item.text for item in ocr_data.raw_texts
        ])
        
        # 根据发票类型推断
        if ocr_data.invoice_type:
            type_to_category = {
                'travel': 'travel',
                'train': 'travel',
                'flight': 'travel',
                'hotel': 'travel',
                'taxi': 'transport',
                'catering': 'entertainment',
            }
            if ocr_data.invoice_type in type_to_category:
                return type_to_category[ocr_data.invoice_type]
        
        # 根据关键词匹配
        for category, keywords in self.CATEGORY_KEYWORDS.items():
            for keyword in keywords:
                if keyword in all_text:
                    return category
        
        return 'other'
    
    def _generate_description(self, ocr_data: InvoiceOCRData) -> str:
        """生成报销描述"""
        parts = []
        
        if ocr_data.seller_name:
            parts.append(f"{ocr_data.seller_name}")
        
        if ocr_data.items:
            item_names = [item.get('name', '') for item in ocr_data.items[:3]]
            if item_names:
                parts.append(f"购买{'、'.join(item_names)}")
        
        if ocr_data.total_amount:
            parts.append(f"金额{ocr_data.total_amount:.2f}元")
        
        return '，'.join(parts) if parts else "日常报销"
    
    def _check_missing_fields(self, ocr_data: InvoiceOCRData) -> List[str]:
        """检查缺失的关键字段"""
        missing = []
        
        # 关键字段检查
        critical_fields = [
            ('invoice_code', '发票代码'),
            ('invoice_number', '发票号码'),
            ('invoice_date', '开票日期'),
            ('total_amount', '金额'),
            ('seller_name', '销售方名称'),
        ]
        
        for field, name in critical_fields:
            value = getattr(ocr_data, field)
            if value is None or value == '':
                missing.append(name)
        
        return missing
    
    def extract_from_multiple(
        self, 
        ocr_results: List[InvoiceOCRData]
    ) -> ExtractedInfo:
        """
        从多个OCR结果中提取信息
        
        Args:
            ocr_results: OCR结果列表
            
        Returns:
            ExtractedInfo: 合并后的提取信息
        """
        result = ExtractedInfo()
        
        if not ocr_results:
            return result
        
        # 合并所有发票信息
        total_amount = 0.0
        all_raw_data = []
        confidences = []
        
        for ocr_data in ocr_results:
            invoice_info = self._extract_invoice_details(ocr_data)
            result.invoices.append(invoice_info)
            
            if ocr_data.total_amount:
                total_amount += ocr_data.total_amount
            elif ocr_data.amount:
                total_amount += ocr_data.amount
            
            confidences.append(ocr_data.overall_confidence)
            all_raw_data.extend([
                {
                    'text': item.text,
                    'confidence': item.confidence,
                    'bbox': item.bbox
                }
                for item in ocr_data.raw_texts
            ])
        
        # 推断主要类别 (取第一个发票的类别或根据金额最大的)
        main_category = self._infer_category(ocr_results[0])
        
        result.report_info = {
            'category': main_category,
            'total_amount': total_amount,
            'description': f"共{len(ocr_results)}张发票，合计{total_amount:.2f}元",
            'invoice_count': len(ocr_results),
        }
        
        result.confidence = sum(confidences) / len(confidences) if confidences else 0.0
        result.raw_ocr_data = all_raw_data
        
        # 检查整体缺失字段
        for ocr_data in ocr_results:
            missing = self._check_missing_fields(ocr_data)
            if missing:
                result.missing_fields.extend(missing)
        
        # 去重
        result.missing_fields = list(set(result.missing_fields))
        
        return result
    
    async def extract_with_llm(
        self, 
        raw_text: str,
        extraction_schema: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        使用LLM进行信息抽取
        
        Args:
            raw_text: 原始文本
            extraction_schema: 抽取schema定义
            
        Returns:
            抽取结果
        """
        if not self.llm_client:
            logger.warning("LLM client not available")
            return {}
        
        try:
            # 构建prompt
            prompt = self._build_extraction_prompt(raw_text, extraction_schema)
            
            # 调用LLM
            response = await self.llm_client.post(
                "/v1/chat/completions",
                json={
                    "model": settings.LLM_MODEL_NAME,
                    "messages": [
                        {"role": "system", "content": "你是一个专业的财务信息抽取助手。请从文本中提取指定的信息，以JSON格式返回。"},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": settings.LLM_TEMPERATURE,
                    "max_tokens": settings.LLM_MAX_TOKENS,
                }
            )
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            # 解析JSON
            try:
                extracted = json.loads(content)
                return extracted
            except json.JSONDecodeError:
                # 尝试从文本中提取JSON
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
                return {}
                
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}")
            return {}
    
    def _build_extraction_prompt(
        self, 
        raw_text: str, 
        schema: Dict[str, Any]
    ) -> str:
        """构建抽取prompt"""
        schema_desc = json.dumps(schema, ensure_ascii=False, indent=2)
        
        prompt = f"""请从以下文本中提取信息，按照指定的schema返回JSON格式结果。

文本内容：
{raw_text}

提取schema：
{schema_desc}

要求：
1. 严格按照schema中的字段名返回
2. 如果某个字段在文本中找不到，返回null
3. 日期格式统一为YYYY-MM-DD
4. 金额保留两位小数

请直接返回JSON，不要添加其他说明。"""
        
        return prompt
    
    def validate_extracted_info(self, info: ExtractedInfo) -> Tuple[bool, List[str]]:
        """
        验证提取的信息
        
        Args:
            info: 提取的信息
            
        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []
        
        # 检查金额
        if info.report_info.get('total_amount', 0) <= 0:
            errors.append("金额必须大于0")
        
        # 检查发票
        if not info.invoices:
            errors.append("未识别到发票信息")
        
        for i, invoice in enumerate(info.invoices):
            if not invoice.get('invoice_code') and not invoice.get('invoice_number'):
                errors.append(f"第{i+1}张发票缺少代码或号码")
            
            if not invoice.get('total_amount'):
                errors.append(f"第{i+1}张发票缺少金额")
        
        # 检查置信度
        if info.confidence < 0.5:
            errors.append(f"识别置信度过低({info.confidence:.2f})")
        
        return len(errors) == 0, errors


# 全局服务实例
_nlp_service: Optional[NLPExtractionService] = None


def get_nlp_service() -> NLPExtractionService:
    """获取NLP服务实例"""
    global _nlp_service
    if _nlp_service is None:
        _nlp_service = NLPExtractionService()
        _nlp_service.initialize()
    return _nlp_service

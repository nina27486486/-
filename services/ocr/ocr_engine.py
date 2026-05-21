"""
OCR引擎服务 - 基于PaddleOCR的发票识别
"""
import os
import re
import hashlib
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np
from PIL import Image

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class OCRResult:
    """OCR识别结果"""
    def __init__(self):
        self.text: str = ""
        self.confidence: float = 0.0
        self.bbox: List[List[int]] = []  # 边界框坐标
        self.field_type: Optional[str] = None  # 字段类型


class InvoiceOCRData:
    """发票OCR数据结构"""
    def __init__(self):
        # 发票基本信息
        self.invoice_code: Optional[str] = None
        self.invoice_number: Optional[str] = None
        self.invoice_date: Optional[datetime] = None
        self.invoice_type: Optional[str] = None
        
        # 金额信息
        self.amount: Optional[float] = None
        self.tax_amount: Optional[float] = None
        self.total_amount: Optional[float] = None
        
        # 销售方信息
        self.seller_name: Optional[str] = None
        self.seller_tax_id: Optional[str] = None
        self.seller_address: Optional[str] = None
        self.seller_bank: Optional[str] = None
        
        # 购买方信息
        self.buyer_name: Optional[str] = None
        self.buyer_tax_id: Optional[str] = None
        self.buyer_address: Optional[str] = None
        self.buyer_bank: Optional[str] = None
        
        # 商品信息
        self.items: List[Dict[str, Any]] = []
        
        # OCR元数据
        self.raw_texts: List[OCRResult] = []
        self.overall_confidence: float = 0.0
        self.processing_time: float = 0.0


class OCREngine:
    """OCR引擎类"""
    
    # 发票字段正则表达式模式
    PATTERNS = {
        'invoice_code': [
            r'发票代码[：:]\s*(\d{10,12})',
            r'(\d{10,12})',  # 10-12位数字
        ],
        'invoice_number': [
            r'发票号码[：:]\s*(\d{8,20})',
            r'No[.:]?\s*(\d{8,20})',
        ],
        'invoice_date': [
            r'(\d{4}[年/-]\d{1,2}[月/-]\d{1,2}[日]?|\d{4}[年/-]\d{1,2}[月/-]\d{1,2})',
            r'开票日期[：:]\s*(\d{4}[年/-]\d{1,2}[月/-]\d{1,2})',
        ],
        'amount': [
            r'(?:小写|¥)\s*([\d,]+\.?\d{0,2})',
            r'合\s*计\s*[¥￥]\s*([\d,]+\.\d{2})',
        ],
        'tax_amount': [
            r'税\s*额\s*[¥￥]?\s*([\d,]+\.\d{2})',
        ],
        'total_amount': [
            r'价税合计[（(]大写[)）][^\n]*[\n\s]*[¥￥]\s*([\d,]+\.\d{2})',
            r'价税合计.*[¥￥]\s*([\d,]+\.?\d{0,2})',
        ],
        'seller_name': [
            r'销\s*售\s*方[\s\S]*?名\s*称[：:]\s*([^\n]{2,100})',
            r'销售方名称[：:]\s*([^\n]+)',
        ],
        'seller_tax_id': [
            r'销\s*售\s*方[\s\S]*?纳税人识别号[：:]\s*([A-Z0-9]{15,20})',
            r'纳税人识别号[：:]\s*([A-Z0-9]{15,20})',
        ],
        'buyer_name': [
            r'购\s*买\s*方[\s\S]*?名\s*称[：:]\s*([^\n]{2,100})',
            r'购买方名称[：:]\s*([^\n]+)',
        ],
        'buyer_tax_id': [
            r'购\s*买\s*方[\s\S]*?纳税人识别号[：:]\s*([A-Z0-9]{15,20})',
        ],
    }
    
    def __init__(self):
        self.ocr = None
        self._initialized = False
        
    def initialize(self):
        """初始化OCR引擎"""
        if self._initialized:
            return
            
        try:
            from paddleocr import PaddleOCR
            
            logger.info("Initializing PaddleOCR engine...")
            
            # 配置OCR参数
            self.ocr = PaddleOCR(
                use_angle_cls=True,
                lang='ch',
                show_log=False,
                use_gpu=settings.OCR_USE_GPU,
                det_model_dir=settings.OCR_Det_MODEL if os.path.exists(settings.OCR_Det_MODEL) else None,
                rec_model_dir=settings.OCR_Rec_MODEL if os.path.exists(settings.OCR_Rec_MODEL) else None,
                cls_model_dir=settings.OCR_CLS_MODEL if os.path.exists(settings.OCR_CLS_MODEL) else None,
            )
            
            self._initialized = True
            logger.info("PaddleOCR engine initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize OCR engine: {e}")
            raise
    
    def preprocess_image(self, image_path: str) -> np.ndarray:
        """
        图像预处理
        
        Args:
            image_path: 图像文件路径
            
        Returns:
            预处理后的图像数组
        """
        # 读取图像
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"无法读取图像: {image_path}")
        
        # 转换为RGB
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # 图像增强
        # 1. 调整对比度和亮度
        alpha = 1.2  # 对比度
        beta = 10    # 亮度
        image = cv2.convertScaleAbs(image, alpha=alpha, beta=beta)
        
        # 2. 去噪
        image = cv2.fastNlMeansDenoisingColored(image, None, 10, 10, 7, 21)
        
        # 3. 如果图像太大，进行缩放
        max_size = 4096
        h, w = image.shape[:2]
        if max(h, w) > max_size:
            scale = max_size / max(h, w)
            new_w = int(w * scale)
            new_h = int(h * scale)
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
        
        return image
    
    def recognize(self, image_path: str) -> InvoiceOCRData:
        """
        识别发票图像
        
        Args:
            image_path: 图像文件路径
            
        Returns:
            InvoiceOCRData: 识别结果
        """
        import time
        start_time = time.time()
        
        if not self._initialized:
            self.initialize()
        
        result = InvoiceOCRData()
        
        try:
            # 预处理图像
            processed_image = self.preprocess_image(image_path)
            
            # 临时保存预处理后的图像
            temp_path = image_path + ".temp.jpg"
            cv2.imwrite(temp_path, cv2.cvtColor(processed_image, cv2.COLOR_RGB2BGR))
            
            # OCR识别
            ocr_result = self.ocr.ocr(temp_path, cls=True)
            
            # 清理临时文件
            if os.path.exists(temp_path):
                os.remove(temp_path)
            
            # 解析OCR结果
            if ocr_result and ocr_result[0]:
                raw_texts = []
                confidences = []
                
                for line in ocr_result[0]:
                    if line:
                        bbox = line[0]
                        text_info = line[1]
                        text = text_info[0]
                        confidence = text_info[1]
                        
                        ocr_item = OCRResult()
                        ocr_item.text = text
                        ocr_item.confidence = confidence
                        ocr_item.bbox = bbox
                        
                        raw_texts.append(ocr_item)
                        confidences.append(confidence)
                
                result.raw_texts = raw_texts
                result.overall_confidence = np.mean(confidences) if confidences else 0.0
                
                # 提取结构化信息
                self._extract_invoice_info(result)
            
            result.processing_time = time.time() - start_time
            
            logger.info(
                f"OCR completed for {image_path}: "
                f"confidence={result.overall_confidence:.3f}, "
                f"time={result.processing_time:.2f}s"
            )
            
        except Exception as e:
            logger.error(f"OCR recognition failed for {image_path}: {e}")
            raise
        
        return result
    
    def _extract_invoice_info(self, data: InvoiceOCRData):
        """
        从OCR文本中提取发票结构化信息
        
        Args:
            data: InvoiceOCRData对象
        """
        # 合并所有文本
        full_text = '\n'.join([item.text for item in data.raw_texts])
        
        # 提取各个字段
        for field_name, patterns in self.PATTERNS.items():
            for pattern in patterns:
                match = re.search(pattern, full_text, re.IGNORECASE | re.DOTALL)
                if match:
                    value = match.group(1).strip() if match.groups() else match.group(0).strip()
                    self._set_field_value(data, field_name, value)
                    break
        
        # 提取发票类型
        data.invoice_type = self._detect_invoice_type(full_text)
        
        # 提取商品明细
        data.items = self._extract_items(data.raw_texts)
    
    def _set_field_value(self, data: InvoiceOCRData, field_name: str, value: str):
        """设置字段值"""
        try:
            if field_name == 'invoice_code':
                data.invoice_code = re.sub(r'\D', '', value)
            elif field_name == 'invoice_number':
                data.invoice_number = re.sub(r'\D', '', value)
            elif field_name == 'invoice_date':
                data.invoice_date = self._parse_date(value)
            elif field_name in ['amount', 'tax_amount', 'total_amount']:
                # 清理金额字符串
                amount_str = value.replace(',', '').replace('¥', '').replace('￥', '').strip()
                amount = float(amount_str)
                setattr(data, field_name, amount)
            elif field_name in ['seller_name', 'buyer_name']:
                # 清理名称
                name = value.strip()
                if len(name) > 2:
                    setattr(data, field_name, name)
            elif field_name in ['seller_tax_id', 'buyer_tax_id']:
                tax_id = re.sub(r'[^A-Z0-9]', '', value.upper())
                setattr(data, field_name, tax_id)
        except Exception as e:
            logger.warning(f"Failed to set field {field_name} with value {value}: {e}")
    
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """解析日期字符串"""
        formats = [
            '%Y年%m月%d日',
            '%Y年%m月%d',
            '%Y-%m-%d',
            '%Y/%m/%d',
            '%Y%m%d',
        ]
        
        # 清理字符串
        date_str = date_str.replace(' ', '')
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        
        return None
    
    def _detect_invoice_type(self, text: str) -> str:
        """检测发票类型"""
        type_keywords = {
            'vat_special': ['增值税专用发票', '专票'],
            'vat_normal': ['增值税普通发票', '普票'],
            'electronic': ['电子普通发票', '电子发票'],
            'toll': ['通行费', '过路费'],
            'taxi': ['出租车', '出租汽车'],
            'train': ['火车票', '铁路'],
            'flight': ['航空', '机票', '电子客票'],
            'hotel': ['住宿', '酒店'],
            'catering': ['餐饮', '餐费', '餐厅'],
        }
        
        for inv_type, keywords in type_keywords.items():
            for keyword in keywords:
                if keyword in text:
                    return inv_type
        
        return 'other'
    
    def _extract_items(self, raw_texts: List[OCRResult]) -> List[Dict[str, Any]]:
        """提取商品明细"""
        items = []
        # 简单的商品行检测逻辑
        # 实际应用中可以使用更复杂的表格结构分析
        
        item_pattern = r'([\u4e00-\u9fa5]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)'
        
        for text_item in raw_texts:
            text = text_item.text
            match = re.search(item_pattern, text)
            if match:
                items.append({
                    'name': match.group(1),
                    'quantity': float(match.group(2)),
                    'unit_price': float(match.group(3)),
                    'amount': float(match.group(4)),
                })
        
        return items
    
    def batch_recognize(self, image_paths: List[str]) -> List[InvoiceOCRData]:
        """
        批量识别
        
        Args:
            image_paths: 图像路径列表
            
        Returns:
            识别结果列表
        """
        results = []
        for path in image_paths:
            try:
                result = self.recognize(path)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to recognize {path}: {e}")
                # 返回空结果
                empty_result = InvoiceOCRData()
                empty_result.overall_confidence = 0.0
                results.append(empty_result)
        
        return results


# 全局OCR引擎实例
_ocr_engine: Optional[OCREngine] = None


def get_ocr_engine() -> OCREngine:
    """获取OCR引擎实例"""
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = OCREngine()
        _ocr_engine.initialize()
    return _ocr_engine

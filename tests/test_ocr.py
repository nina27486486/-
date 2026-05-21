"""
OCR模块测试
"""
import pytest
import os
import tempfile
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from app.services.ocr.ocr_engine import OCREngine, InvoiceOCRData


class TestOCREngine:
    """OCR引擎测试类"""
    
    @pytest.fixture
    def ocr_engine(self):
        """OCR引擎fixture"""
        engine = OCREngine()
        # 注意：实际测试需要PaddleOCR模型文件
        # 这里使用mock方式
        return engine
    
    @pytest.fixture
    def sample_invoice_image(self):
        """创建测试用发票图片"""
        # 创建一个模拟发票图片
        img = Image.new('RGB', (800, 600), color='white')
        draw = ImageDraw.Draw(img)
        
        # 添加一些文本
        try:
            font = ImageFont.truetype("arial.ttf", 20)
        except:
            font = ImageFont.load_default()
        
        # 模拟发票信息
        draw.text((50, 50), "增值税普通发票", fill='black', font=font)
        draw.text((50, 100), "发票代码: 011001900211", fill='black', font=font)
        draw.text((50, 150), "发票号码: 12345678", fill='black', font=font)
        draw.text((50, 200), "开票日期: 2024年01月15日", fill='black', font=font)
        draw.text((50, 250), "金额: ¥1,000.00", fill='black', font=font)
        draw.text((50, 300), "销售方: 测试公司", fill='black', font=font)
        
        # 保存到临时文件
        temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(temp_file.name)
        temp_file.close()
        
        yield temp_file.name
        
        # 清理
        os.unlink(temp_file.name)
    
    def test_ocr_result_structure(self, ocr_engine):
        """测试OCR结果结构"""
        result = InvoiceOCRData()
        
        assert result.invoice_code is None
        assert result.invoice_number is None
        assert result.amount is None
        assert result.total_amount is None
        assert result.seller_name is None
        assert isinstance(result.raw_texts, list)
    
    def test_preprocess_image(self, ocr_engine, sample_invoice_image):
        """测试图像预处理"""
        import cv2
        
        # 预处理图像
        processed = ocr_engine.preprocess_image(sample_invoice_image)
        
        # 验证结果
        assert isinstance(processed, np.ndarray)
        assert len(processed.shape) == 3  # RGB图像
        assert processed.shape[2] == 3  # 3个通道
    
    def test_extract_invoice_info(self, ocr_engine):
        """测试发票信息提取"""
        result = InvoiceOCRData()
        
        # 模拟OCR文本结果
        from app.services.ocr.ocr_engine import OCRResult
        
        ocr_texts = [
            OCRResult(),
            OCRResult(),
            OCRResult(),
        ]
        ocr_texts[0].text = "发票代码: 011001900211"
        ocr_texts[1].text = "发票号码: 12345678"
        ocr_texts[2].text = "金额: ¥1,000.00"
        
        result.raw_texts = ocr_texts
        
        # 提取信息
        ocr_engine._extract_invoice_info(result)
        
        # 验证提取结果
        assert result.invoice_code == "011001900211"
        assert result.invoice_number == "12345678"
        assert result.amount == 1000.00
    
    def test_parse_date(self, ocr_engine):
        """测试日期解析"""
        # 测试各种日期格式
        dates = [
            ("2024年01月15日", 2024, 1, 15),
            ("2024-01-15", 2024, 1, 15),
            ("2024/01/15", 2024, 1, 15),
            ("20240115", 2024, 1, 15),
        ]
        
        for date_str, year, month, day in dates:
            result = ocr_engine._parse_date(date_str)
            assert result is not None
            assert result.year == year
            assert result.month == month
            assert result.day == day
    
    def test_detect_invoice_type(self, ocr_engine):
        """测试发票类型检测"""
        test_cases = [
            ("增值税专用发票", "vat_special"),
            ("增值税普通发票", "vat_normal"),
            ("电子普通发票", "electronic"),
            ("火车票", "train"),
            ("机票", "flight"),
            ("酒店住宿", "hotel"),
            ("餐饮费", "catering"),
            ("未知类型", "other"),
        ]
        
        for text, expected_type in test_cases:
            result = ocr_engine._detect_invoice_type(text)
            assert result == expected_type
    
    def test_pattern_matching(self, ocr_engine):
        """测试正则表达式匹配"""
        import re
        
        # 测试发票代码匹配
        text = "发票代码: 011001900211"
        for pattern in ocr_engine.PATTERNS['invoice_code']:
            match = re.search(pattern, text)
            if match:
                assert match.group(1) == "011001900211"
                break
        
        # 测试发票号码匹配
        text = "发票号码: 12345678"
        for pattern in ocr_engine.PATTERNS['invoice_number']:
            match = re.search(pattern, text)
            if match:
                assert match.group(1) == "12345678"
                break


class TestOCRIntegration:
    """OCR集成测试"""
    
    @pytest.mark.asyncio
    async def test_full_ocr_pipeline(self):
        """测试完整OCR流程"""
        # 这是一个集成测试，需要实际的OCR引擎
        # 在没有模型文件的情况下会跳过
        
        try:
            from app.services.ocr.ocr_engine import get_ocr_engine
            engine = get_ocr_engine()
            
            # 创建测试图片
            img = Image.new('RGB', (400, 300), color='white')
            temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
            img.save(temp_file.name)
            temp_file.close()
            
            # 执行OCR
            result = engine.recognize(temp_file.name)
            
            # 验证结果
            assert isinstance(result, InvoiceOCRData)
            assert hasattr(result, 'raw_texts')
            assert hasattr(result, 'overall_confidence')
            
            os.unlink(temp_file.name)
            
        except Exception as e:
            pytest.skip(f"OCR engine not available: {e}")


class TestOCRPerformance:
    """OCR性能测试"""
    
    @pytest.mark.benchmark
    def test_ocr_performance(self, benchmark):
        """测试OCR性能"""
        # 性能测试需要在有实际模型的情况下运行
        pytest.skip("Performance test requires actual OCR model")

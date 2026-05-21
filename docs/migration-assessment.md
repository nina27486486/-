# Python → Java 技术迁移可行性评估报告

## 一、现有系统架构分析

### 1.1 当前技术栈全景

| 层级 | 当前技术 | 代码量(行) | 复杂度 |
|------|----------|-----------|--------|
| Web框架 | FastAPI + Uvicorn | ~300 | 低 |
| 数据模型 | SQLAlchemy 2.0 (异步) | ~250 | 中 |
| API校验 | Pydantic v2 | ~200 | 低 |
| OCR引擎 | PaddleOCR + OpenCV | ~350 | **高** |
| NLP服务 | Transformers + 自研 | ~300 | **高** |
| 规则引擎 | 自研(函数式) | ~450 | 中 |
| 合规检查 | 自研(异步) | ~350 | 中 |
| 审核Agent | 自研(长链推理) | ~350 | 中 |
| 意见生成 | 自研 | ~300 | 中 |
| 前端 | HTML + Tailwind CSS | ~500 | 低 |

### 1.2 核心功能模块识别

```
┌─────────────────────────────────────────────────────────────────────┐
│                        模块依赖关系图                                │
└─────────────────────────────────────────────────────────────────────┘

  API层 (expense.py)
    │
    ├─── OCR引擎 (ocr_engine.py)          ← 核心难点 #1
    │     ├── PaddleOCR (Python专属)
    │     ├── OpenCV (跨语言)
    │     └── NumPy (Python专属)
    │
    ├─── NLP服务 (extraction_service.py)   ← 核心难点 #2
    │     ├── Transformers/HuggingFace (Python专属)
    │     ├── 正则表达式 (跨语言)
    │     └── LLM API调用 (跨语言)
    │
    ├─── 规则引擎 (rule_engine.py)         ← 可直接迁移
    │     └── 自研逻辑 (语言无关)
    │
    ├─── 合规检查 (compliance_checker.py)  ← 可直接迁移
    │     └── 自研逻辑 (语言无关)
    │
    ├─── 意见生成 (opinion_generator.py)   ← 可直接迁移
    │     └── 自研逻辑 (语言无关)
    │
    └─── 审核Agent (audit_agent.py)        ← 需适配
          └── asyncio → Java并发模型
```

### 1.3 Python特性依赖度分析

| Python特性 | 使用程度 | Java替代难度 | 说明 |
|------------|---------|-------------|------|
| asyncio 异步 | 高 | 中 | Java有CompletableFuture/Virtual Thread |
| 动态类型 | 中 | 低 | Java强类型更安全 |
| 函数式编程 | 中 | 低 | Java 8+ Lambda支持 |
| dataclass | 中 | 低 | Java Record/Lombok |
| 正则表达式 | 高 | 低 | Java原生支持 |
| 列表推导/生成器 | 低 | 低 | Java Stream API |
| **PaddleOCR** | **高** | **高** | **无Java原生版本** |
| **PyTorch/Transformers** | **高** | **高** | **Java生态薄弱** |

---

## 二、第三方依赖兼容性检查

### 2.1 依赖逐项分析

| Python依赖 | 用途 | Java替代方案 | 兼容性 | 迁移难度 |
|------------|------|-------------|--------|---------|
| **FastAPI** | Web框架 | Spring Boot 3.x | ✅ 完全替代 | ⭐ 低 |
| **SQLAlchemy** | ORM | MyBatis-Plus / JPA | ✅ 完全替代 | ⭐ 低 |
| **Pydantic** | 数据校验 | Jakarta Validation | ✅ 完全替代 | ⭐ 低 |
| **asyncpg** | PostgreSQL驱动 | HikariCP + R2DBC | ✅ 完全替代 | ⭐⭐ 中 |
| **Redis** | 缓存 | Spring Data Redis | ✅ 完全替代 | ⭐ 低 |
| **PaddleOCR** | OCR识别 | ⚠️ 见下方详细分析 | ❌ 无直接替代 | ⭐⭐⭐⭐⭐ 极高 |
| **OpenCV** | 图像处理 | OpenCV Java绑定 | ✅ 有Java版 | ⭐⭐ 中 |
| **NumPy** | 数值计算 | ND4J / Ejml | ⚠️ 部分替代 | ⭐⭐⭐ 高 |
| **PyTorch** | 深度学习 | DJL (Deep Java Library) | ⚠️ 有限替代 | ⭐⭐⭐⭐ 高 |
| **Transformers** | NLP模型 | DJL + ONNX Runtime | ⚠️ 有限替代 | ⭐⭐⭐⭐ 高 |
| **Pillow** | 图像处理 | ImageIO / Thumbnailator | ✅ 完全替代 | ⭐ 低 |
| **pdf2image** | PDF转图片 | Apache PDFBox | ✅ 完全替代 | ⭐ 低 |
| **python-jose** | JWT | jjwt | ✅ 完全替代 | ⭐ 低 |
| **httpx** | HTTP客户端 | OkHttp / WebClient | ✅ 完全替代 | ⭐ 低 |
| **pytest** | 测试 | JUnit 5 | ✅ 完全替代 | ⭐ 低 |

### 2.2 核心难点：PaddleOCR 迁移方案

PaddleOCR 是本系统最核心的AI组件，**没有Java原生版本**。以下是三种替代方案：

#### 方案A：微服务调用（推荐 ⭐）

```
┌──────────────┐     HTTP/gRPC     ┌──────────────────┐
│  Java后端    │ ──────────────────▶│  Python OCR服务  │
│  (Spring)    │ ◀──────────────────│  (PaddleOCR)     │
└──────────────┘                    └──────────────────┘
```

- **优点**：保留PaddleOCR全部能力，迁移成本最低
- **缺点**：增加网络开销（约50-100ms），需维护两个服务
- **适用**：对OCR准确率要求极高的场景

#### 方案B：ONNX Runtime 推理

```
┌──────────────┐                    ┌──────────────────┐
│  Java后端    │ ──ONNX Runtime──▶ │  ONNX模型文件    │
│  (Spring)    │                    │  (从Paddle导出)  │
└──────────────┘                    └──────────────────┘
```

- **优点**：纯Java部署，无额外服务
- **缺点**：模型转换复杂，部分模型不支持导出，后处理逻辑需Java重写
- **适用**：模型可完整导出为ONNX格式的场景

#### 方案C：商业OCR API

```
┌──────────────┐     HTTPS      ┌──────────────────┐
│  Java后端    │ ──────────────▶│  百度OCR API     │
│  (Spring)    │                │  / 腾讯OCR API   │
└──────────────┘                └──────────────────┘
```

- **优点**：零运维，开箱即用
- **缺点**：按量付费，数据安全风险，依赖网络
- **适用**：预算充足、对数据安全要求不高的场景

### 2.3 核心难点：NLP/LLM 迁移方案

| 方案 | 说明 | 推荐度 |
|------|------|--------|
| DJL + ONNX Runtime | 使用Deep Java Library加载ONNX模型 | ⭐⭐⭐ |
| LLM API调用 | 调用Qwen/ChatGLM的HTTP API | ⭐⭐⭐⭐ |
| Python微服务 | NLP服务独立部署为Python微服务 | ⭐⭐⭐⭐⭐ |
| 自研规则匹配 | 放弃深度学习，纯规则匹配 | ⭐⭐ |

---

## 三、Java技术选型方案

### 3.1 推荐技术栈

| 层级 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| **JDK** | OpenJDK | 21 LTS | 支持Virtual Thread |
| **框架** | Spring Boot | 3.2+ | 企业级标准 |
| **ORM** | MyBatis-Plus | 3.5+ | 灵活SQL + 代码生成 |
| **缓存** | Spring Data Redis | 3.2+ | Redis操作封装 |
| **数据库** | PostgreSQL | 15 | 保持不变 |
| **连接池** | HikariCP | 5.x | 高性能连接池 |
| **异步** | Virtual Thread / CompletableFuture | JDK21 | 替代Python asyncio |
| **OCR** | PaddleOCR微服务 | - | Python独立服务 |
| **NLP** | LLM API / DJL | - | 按需选择 |
| **规则引擎** | Drools | 8.x | 专业规则引擎 |
| **消息队列** | RabbitMQ / Redis Stream | - | 异步任务 |
| **对象存储** | MinIO Java SDK | - | 兼容S3 |
| **认证** | Spring Security + jjwt | - | JWT认证 |
| **API文档** | SpringDoc (Swagger) | 2.x | 自动生成API文档 |
| **日志** | SLF4J + Logback | - | 标准日志 |
| **监控** | Micrometer + Prometheus | - | 指标监控 |
| **测试** | JUnit 5 + Mockito | - | 单元测试 |
| **构建** | Maven / Gradle | - | 项目构建 |

### 3.2 项目结构设计

```
expense-audit-agent-java/
├── pom.xml                                    # Maven配置
├── src/
│   ├── main/
│   │   ├── java/com/company/expense/
│   │   │   ├── ExpenseAuditApplication.java   # 启动类
│   │   │   │
│   │   │   ├── config/                        # 配置类
│   │   │   │   ├── SecurityConfig.java
│   │   │   │   ├── RedisConfig.java
│   │   │   │   ├── CorsConfig.java
│   │   │   │   └── AsyncConfig.java
│   │   │   │
│   │   │   ├── controller/                    # API控制器
│   │   │   │   ├── ExpenseController.java
│   │   │   │   ├── AuditController.java
│   │   │   │   └── ReportController.java
│   │   │   │
│   │   │   ├── entity/                        # 数据实体
│   │   │   │   ├── BaseEntity.java
│   │   │   │   ├── User.java
│   │   │   │   ├── ExpenseReport.java
│   │   │   │   ├── Invoice.java
│   │   │   │   ├── AuditRecord.java
│   │   │   │   ├── AuditOpinion.java
│   │   │   │   └── FinancialRule.java
│   │   │   │
│   │   │   ├── dto/                           # 数据传输对象
│   │   │   │   ├── request/
│   │   │   │   │   ├── ExpenseSubmitRequest.java
│   │   │   │   │   └── AuditRequest.java
│   │   │   │   └── response/
│   │   │   │       ├── ExpenseResponse.java
│   │   │   │       ├── AuditResponse.java
│   │   │   │       └── AuditOpinionResponse.java
│   │   │   │
│   │   │   ├── enums/                         # 枚举类
│   │   │   │   ├── ExpenseStatus.java
│   │   │   │   ├── InvoiceType.java
│   │   │   │   ├── AuditResult.java
│   │   │   │   └── IssueType.java
│   │   │   │
│   │   │   ├── mapper/                        # MyBatis Mapper
│   │   │   │   ├── UserMapper.java
│   │   │   │   ├── ExpenseReportMapper.java
│   │   │   │   └── AuditRecordMapper.java
│   │   │   │
│   │   │   ├── service/                       # 业务服务
│   │   │   │   ├── ExpenseService.java
│   │   │   │   ├── AuditService.java
│   │   │   │   ├── FileStorageService.java
│   │   │   │   │
│   │   │   │   ├── ocr/                       # OCR服务
│   │   │   │   │   ├── OcrService.java
│   │   │   │   │   ├── PaddleOcrClient.java   # 调用Python微服务
│   │   │   │   │   └── InvoiceOcrData.java
│   │   │   │   │
│   │   │   │   ├── nlp/                       # NLP服务
│   │   │   │   │   ├── ExtractionService.java
│   │   │   │   │   └── LlmClient.java
│   │   │   │   │
│   │   │   │   ├── audit/                     # 审核服务
│   │   │   │   │   ├── RuleEngine.java
│   │   │   │   │   ├── ComplianceChecker.java
│   │   │   │   │   └── OpinionGenerator.java
│   │   │   │   │
│   │   │   │   └── agent/                     # 审核Agent
│   │   │   │       ├── AuditAgent.java
│   │   │   │       ├── AuditContext.java
│   │   │   │       └── AuditStep.java
│   │   │   │
│   │   │   └── common/                        # 公共模块
│   │   │       ├── Result.java                # 统一返回
│   │   │       ├── PageResult.java            # 分页返回
│   │   │       └── Constants.java             # 常量
│   │   │
│   │   └── resources/
│   │       ├── application.yml                # 主配置
│   │       ├── application-dev.yml            # 开发配置
│   │       ├── application-prod.yml           # 生产配置
│   │       ├── mapper/                        # MyBatis XML
│   │       └── db/migration/                  # Flyway迁移
│   │
│   └── test/                                  # 测试代码
│       └── java/com/company/expense/
│           ├── service/
│           ├── controller/
│           └── AuditAgentTest.java
│
├── ocr-service/                               # Python OCR微服务
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
│
└── docker-compose.yml
```

---

## 四、数据模型转换方案

### 4.1 Python → Java 实体映射

| Python (SQLAlchemy) | Java (MyBatis-Plus) | 说明 |
|---------------------|---------------------|------|
| `Mapped[int]` | `Long` / `Integer` | 主键用Long |
| `Mapped[str]` | `String` | 字符串 |
| `Mapped[float]` | `BigDecimal` | 金额用BigDecimal避免精度问题 |
| `Mapped[datetime]` | `LocalDateTime` | 日期时间 |
| `Mapped[bool]` | `Boolean` | 布尔 |
| `Mapped[dict]` (JSON) | `String` + JSON处理器 | JSON字段 |
| `Enum` | `@EnumValue` (MyBatis-Plus) | 枚举存储 |
| `relationship()` | `@TableField(exist=false)` + 关联查询 | 关联关系 |

### 4.2 关键实体转换示例

**Python:**
```python
class ExpenseReport(Base):
    __tablename__ = "expense_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_no: Mapped[str] = mapped_column(String(50), unique=True)
    total_amount: Mapped[float] = mapped_column(Float)
    status: Mapped[ExpenseStatus] = mapped_column(Enum(ExpenseStatus))
```

**Java:**
```java
@Data
@TableName("expense_reports")
public class ExpenseReport extends BaseEntity {
    @TableId(type = IdType.AUTO)
    private Long id;
    
    @TableField("report_no")
    private String reportNo;
    
    @TableField("total_amount")
    private BigDecimal totalAmount;  // Float → BigDecimal
    
    @TableField("status")
    @EnumValue
    private ExpenseStatus status;
}
```

### 4.3 数据库兼容性

- **表结构**：完全兼容，无需修改
- **索引**：完全兼容
- **枚举存储**：需统一为字符串存储（推荐）
- **JSON字段**：PostgreSQL原生JSONB，Java端用Jackson处理

---

## 五、性能与可扩展性预期

### 5.1 性能对比预估

| 指标 | Python (FastAPI) | Java (Spring Boot) | 对比 |
|------|-----------------|-------------------|------|
| API响应时间 | ~50ms | ~30ms | Java快40% |
| 并发处理能力 | ~1000 req/s | ~3000 req/s | Java快3x |
| 内存占用 | ~500MB | ~300MB | Java省40% |
| 冷启动时间 | ~3s | ~8s | Python快 |
| OCR处理时间 | ~1.5s | ~1.5s (微服务调用) | 持平 |
| 规则引擎执行 | ~50ms | ~20ms | Java快2.5x |
| GC暂停 | 无 | ~10ms (G1GC) | Python优 |

### 5.2 可扩展性对比

| 维度 | Python | Java | 说明 |
|------|--------|------|------|
| 水平扩展 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Java线程模型更优 |
| 微服务化 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Spring Cloud生态成熟 |
| 企业集成 | ⭐⭐ | ⭐⭐⭐⭐⭐ | Java企业级生态 |
| AI/ML集成 | ⭐⭐⭐⭐⭐ | ⭐⭐ | Python绝对优势 |
| 规则引擎 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Drools专业级 |

---

## 六、迁移工作量估算

### 6.1 模块迁移工作量

| 模块 | 代码行数 | 迁移工作量(人天) | 难度 | 说明 |
|------|---------|-----------------|------|------|
| 项目搭建+配置 | - | 3 | ⭐ | Spring Boot初始化 |
| 数据模型+Mapper | ~250 | 3 | ⭐ | 直接转换 |
| API接口层 | ~300 | 4 | ⭐ | Spring MVC重写 |
| OCR服务(微服务方案) | ~350 | 8 | ⭐⭐⭐ | Python微服务+Java客户端 |
| OCR服务(ONNX方案) | ~350 | 20 | ⭐⭐⭐⭐⭐ | 模型转换+Java推理 |
| NLP服务 | ~300 | 5 | ⭐⭐ | LLM API调用 |
| 规则引擎 | ~450 | 8 | ⭐⭐ | Drools重写 |
| 合规检查 | ~350 | 5 | ⭐⭐ | 逻辑直接迁移 |
| 意见生成 | ~300 | 4 | ⭐ | 逻辑直接迁移 |
| 审核Agent | ~350 | 6 | ⭐⭐ | 异步模型适配 |
| 认证授权 | - | 3 | ⭐ | Spring Security |
| 文件上传 | - | 2 | ⭐ | Spring MultipartFile |
| 单元测试 | - | 5 | ⭐ | JUnit重写 |
| 集成测试 | - | 5 | ⭐⭐ | 测试框架迁移 |
| 部署配置 | - | 3 | ⭐ | Docker+K8s |
| **合计** | | **63-75人天** | | **约3-4个月(2人)** |

### 6.2 工作量分布

```
████████████████████████████████████████ 40%  业务逻辑迁移
████████████████████                    25%  AI/OCR适配
██████████████                          18%  测试验证
██████                                  10%  基础设施
████                                     7%  部署运维
```

---

## 七、风险评估

### 7.1 风险矩阵

| 风险项 | 概率 | 影响 | 风险等级 | 缓解措施 |
|--------|------|------|---------|---------|
| PaddleOCR无法完整迁移到Java | 高 | 高 | 🔴 严重 | 采用微服务方案保留Python OCR |
| ONNX模型转换失败 | 中 | 高 | 🟠 高 | 提前验证模型导出，备选微服务方案 |
| 审核准确率下降 | 中 | 高 | 🟠 高 | 并行运行对比测试 |
| 迁移周期超预期 | 中 | 中 | 🟡 中 | 分阶段迁移，优先核心模块 |
| Java异步模型适配困难 | 低 | 中 | 🟡 中 | 使用Virtual Thread简化 |
| 团队Java技能不足 | 中 | 中 | 🟡 中 | 培训+代码Review |
| 数据库迁移数据丢失 | 低 | 高 | 🟡 中 | 完整备份+灰度切换 |
| LLM API调用不兼容 | 低 | 低 | 🟢 低 | HTTP API通用兼容 |

### 7.2 最大风险：OCR能力迁移

**风险描述**：PaddleOCR 是Python生态独有的OCR引擎，其检测模型(DB++)、识别模型(SVTR)、版面分析模型(PP-Structure)均深度绑定PaddlePaddle框架，无法直接在Java中运行。

**影响范围**：如果OCR能力受损，整个系统的核心价值（自动识别发票信息）将大打折扣。

**缓解方案**：

| 方案 | 可行性 | 准确率 | 成本 | 推荐度 |
|------|--------|--------|------|--------|
| Python OCR微服务 | ✅ 高 | 100% | 中 | ⭐⭐⭐⭐⭐ |
| ONNX Runtime推理 | ⚠️ 中 | 95% | 高 | ⭐⭐⭐ |
| 百度OCR API | ✅ 高 | 98% | 持续 | ⭐⭐⭐ |
| Tesseract OCR | ✅ 高 | 70% | 低 | ⭐⭐ |

---

## 八、分阶段实施计划

### Phase 1：基础框架搭建（2周）

```
目标：建立Java项目骨架，完成基础设施

✓ Spring Boot 3.2 项目初始化
✓ 数据库连接 + MyBatis-Plus配置
✓ Redis配置
✓ Spring Security + JWT认证
✓ 统一返回格式 + 全局异常处理
✓ API文档 (SpringDoc)
✓ 日志配置 (SLF4J + Logback)
✓ Docker配置
```

### Phase 2：核心业务迁移（3周）

```
目标：迁移非AI依赖的业务模块

✓ 数据实体 + Mapper (从Python模型转换)
✓ 枚举类定义
✓ 报销单CRUD API
✓ 文件上传服务
✓ 规则引擎 (Drools)
✓ 合规检查器
✓ 审核意见生成器
```

### Phase 3：AI服务集成（3周）

```
目标：集成OCR和NLP能力

方案A（推荐）：Python微服务
✓ 部署PaddleOCR Python微服务
✓ Java HTTP/gRPC客户端
✓ NLP LLM API集成
✓ 服务间通信优化

方案B：ONNX推理
✓ PaddleOCR模型导出为ONNX
✓ Java ONNX Runtime集成
✓ 后处理逻辑Java重写
✓ 准确率验证
```

### Phase 4：审核Agent实现（2周）

```
目标：实现长链推理审核Agent

✓ AuditAgent核心逻辑
✓ 审核步骤编排
✓ 异步处理 (Virtual Thread)
✓ 审核结果存储
✓ 人工复核流程
```

### Phase 5：测试与验证（2周）

```
目标：全面测试，确保质量

✓ 单元测试 (覆盖率≥80%)
✓ 集成测试
✓ 性能测试 (对比Python版本)
✓ 准确率对比测试
✓ 安全测试
✓ 压力测试
```

### Phase 6：灰度上线（1周）

```
目标：安全切换到Java版本

✓ 双系统并行运行
✓ 流量灰度切换 (10% → 50% → 100%)
✓ 结果对比验证
✓ 全量切换
✓ Python版本下线
```

**总周期：约13周（3个月）**

---

## 九、测试验证方法

### 9.1 准确率对比测试

```
方法：准备100份标注好的报销单样本
     分别用Python和Java版本审核
     对比审核结果一致性

通过标准：
  - 审核结果一致率 ≥ 99%
  - 金额识别准确率 ≥ 98%
  - 发票信息提取完整率 ≥ 95%
```

### 9.2 性能基准测试

```
测试场景：
  1. 单份报销单审核延迟 (P50/P95/P99)
  2. 100并发审核吞吐量
  3. 持续1小时稳定性测试
  4. 数据库压力测试

通过标准：
  - P95延迟 ≤ 2秒
  - 吞吐量 ≥ 50份/分钟
  - 无内存泄漏
  - 错误率 ≤ 0.1%
```

### 9.3 回归测试

```
每次代码变更后自动运行：
  - 全部单元测试
  - API接口测试
  - 规则引擎测试
  - OCR识别测试（样本集）
```

---

## 十、回滚机制

### 10.1 回滚策略

| 阶段 | 回滚方式 | 回滚时间 | 数据影响 |
|------|---------|---------|---------|
| Phase 1-2 | 切换DNS到Python版本 | <5分钟 | 无 |
| Phase 3 | 关闭Java OCR调用，切回Python | <10分钟 | 无 |
| Phase 4 | 停止Java审核，切回Python | <5分钟 | 需同步审核记录 |
| Phase 5 | 流量全切回Python | <5分钟 | 需同步数据 |
| Phase 6 | 全量回滚 | <30分钟 | 需数据同步 |

### 10.2 数据同步方案

```
┌──────────────┐    双写     ┌──────────────┐
│  Python版本  │ ◀────────▶ │  Java版本    │
│  (旧)        │   数据同步  │  (新)        │
└──────────────┘            └──────────────┘
         │                         │
         └─────────┬───────────────┘
                   ▼
           ┌──────────────┐
           │  PostgreSQL  │
           │  (共享数据库) │
           └──────────────┘
```

- 灰度期间共享同一数据库
- 审核记录写入同一张表，通过`audit_type`字段区分
- 回滚时无需数据迁移

---

## 十一、结论与建议

### 11.1 可行性结论

| 评估维度 | 结论 | 说明 |
|---------|------|------|
| 技术可行性 | ✅ 可行 | 核心业务逻辑可直接迁移 |
| AI能力可行性 | ⚠️ 有条件 | 需保留Python OCR微服务 |
| 性能预期 | ✅ 提升 | Java并发性能优于Python |
| 迁移成本 | ⚠️ 中等 | 约3个月/2人 |
| 风险可控性 | ✅ 可控 | 分阶段迁移+灰度切换 |

### 11.2 最终建议

**推荐方案：Java主体 + Python OCR微服务（混合架构）**

```
┌─────────────────────────────────────────────────────────────────┐
│                      推荐混合架构                                │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              Java 主服务 (Spring Boot)                    │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │   │
│  │  │ API接口  │ │ 规则引擎 │ │ 合规检查 │ │ 审核Agent│  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘  │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐               │   │
│  │  │ 意见生成 │ │ 数据持久 │ │ 认证授权 │               │   │
│  │  └──────────┘ └──────────┘ └──────────┘               │   │
│  └────────────────────────┬────────────────────────────────┘   │
│                           │ HTTP/gRPC                          │
│                           ▼                                    │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │           Python AI微服务 (FastAPI)                       │   │
│  │  ┌──────────┐ ┌──────────┐                               │   │
│  │  │ PaddleOCR│ │ NLP/LLM  │                               │   │
│  │  └──────────┘ └──────────┘                               │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**理由**：
1. **保留OCR核心能力**：PaddleOCR在中文发票识别领域无可替代
2. **Java企业级优势**：并发处理、事务管理、生态成熟
3. **渐进式迁移**：降低风险，可逐步替换
4. **团队技能匹配**：Java开发人员更易招聘

### 11.3 不建议迁移的场景

- 团队仅有Python开发经验
- 项目预算有限（<3人月）
- 对OCR准确率要求极高且无法接受微服务架构
- 系统已稳定运行，无扩展需求

### 11.4 强烈建议迁移的场景

- 需要与现有Java企业系统集成（ERP/OA）
- 并发量超过Python处理能力
- 团队以Java为主
- 需要Drools等专业规则引擎
- 对事务一致性要求高

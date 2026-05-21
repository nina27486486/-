# 企业财务报销单智能审核Agent系统

## 系统概述

企业财务报销单智能审核Agent系统是一款专门针对职场办公自动化场景设计的AI驱动解决方案，旨在解决传统人工审核流程中存在的"效率低、易出错、标准不统一"的核心痛点。

### 核心性能指标

| 指标 | 目标值 | 说明 |
|------|--------|------|
| 审核准确率 | ≥ 98% | AI+规则引擎双重校验 |
| 单份审核时间 | ≤ 2分钟 | 人工平均15分钟 |
| 月处理能力 | ≥ 200份 | 支持业务扩展 |

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户交互层                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │  报销单上传  │  │  审核结果   │  │  统计报表   │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    智能审核Agent (长链推理)                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │ 文档预处理│ │ OCR识别  │ │ NLP提取  │ │ 合规检查 │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                        │
│  │ 异常检测 │ │ 意见生成 │ │ 决策输出 │                        │
│  └──────────┘ └──────────┘ └──────────┘                        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      数据处理层                                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │PaddleOCR │ │BERT/LLM  │ │ 规则引擎 │ │ 工作流   │          │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘          │
└─────────────────────────────────────────────────────────────────┘
```

## 核心功能

### 1. 报销单信息自动识别
- **OCR识别**: 基于PaddleOCR的发票信息精准提取
- **支持类型**: 增值税专用发票、普通发票、电子发票、火车票、机票等
- **提取字段**: 发票代码、发票号码、金额、日期、销售方信息等

### 2. 财务制度智能比对
- **规则引擎**: 14+条内置财务规则
- **规则类型**: 硬性规则、软性规则、动态规则
- **覆盖范围**: 金额限制、日期限制、审批流程、发票规范

### 3. 多维度合规检查
- ✅ 发票真伪验证
- ✅ 报销金额合规性检查
- ✅ 审批流程完整性审核
- ✅ 时间合规性检查
- ✅ 业务逻辑检查（重复报销、连号发票）

### 4. 异常处理机制
- **自动检测**: 异常模式识别、风险评分计算
- **意见生成**: 详细、规范的审核意见
- **整改建议**: 针对性的修改建议
- **规则引用**: 引用相关财务制度条款

## 技术栈

| 层级 | 技术选型 |
|------|----------|
| **前端** | HTML5 + Tailwind CSS + Vanilla JS |
| **后端** | Python 3.11 + FastAPI |
| **AI/OCR** | PaddleOCR + Transformers |
| **数据库** | PostgreSQL 15 + Redis 7 |
| **消息队列** | Redis Stream |
| **对象存储** | MinIO |
| **容器化** | Docker + Docker Compose |

## 快速开始

### 方式一：Windows 本地部署（推荐，无需 Docker）

#### 环境要求

- Python 3.9 - 3.11
- Windows 10/11

#### 部署步骤

```powershell
# 1. 进入项目目录
cd expense-audit-agent

# 2. 启动后端（双击运行或命令行）
start.bat

# 3. 启动前端（新窗口）
start-frontend.bat
```

访问系统：
- 前端界面：http://localhost:8080
- 后端 API：http://localhost:8000
- API 文档：http://localhost:8000/docs

### 方式二：Docker 部署

#### 环境要求

- Docker 20.10+
- Docker Compose 2.0+
- 4核CPU / 8GB内存 / 50GB存储

#### 部署步骤

```bash
# 1. 克隆仓库
git clone <repository-url>
cd expense-audit-agent

# 2. 配置环境变量
cp config/.env.example config/.env
# 编辑 config/.env 设置必要配置

# 3. 启动服务
docker-compose up -d

# 4. 访问系统
# 前端: http://localhost
# API文档: http://localhost:8000/docs
```

### 开发环境

```bash
# 后端开发
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# 前端开发
cd frontend
# 直接打开 index.html 或使用 Live Server
```

## 项目结构

```
expense-audit-agent/
├── backend/                    # 后端服务
│   ├── app/
│   │   ├── api/               # API接口
│   │   ├── core/              # 核心配置
│   │   ├── models/            # 数据模型
│   │   ├── schemas/           # Pydantic模型
│   │   ├── services/          # 业务服务
│   │   │   ├── ocr/          # OCR服务
│   │   │   ├── nlp/          # NLP服务
│   │   │   └── audit/        # 审核服务
│   │   ├── agents/            # AI Agent
│   │   └── db/                # 数据库
│   ├── tests/                 # 测试用例
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                   # 前端应用
│   ├── index.html
│   ├── Dockerfile
│   └── nginx.conf
├── docs/                       # 文档
│   ├── architecture.md        # 架构设计
│   └── deployment.md          # 部署文档
├── config/                     # 配置文件
│   └── .env.example
├── docker-compose.yml          # 编排文件
└── README.md
```

## API接口

### 核心接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/expenses/upload` | POST | 上传发票文件 |
| `/api/v1/expenses/submit` | POST | 提交报销单 |
| `/api/v1/expenses/{id}/audit` | POST | 执行智能审核 |
| `/api/v1/expenses` | GET | 获取报销单列表 |
| `/api/v1/expenses/{id}` | GET | 获取报销单详情 |
| `/health` | GET | 健康检查 |

### 审核流程

```
1. 上传发票文件 → 返回file_id
2. 提交报销单 (file_ids + 报销信息) → 返回expense_id
3. 触发智能审核 → 返回审核结果
4. 查看审核详情 → 获取详细意见
```

## 测试

```bash
# 运行测试
cd backend
pytest tests/ -v

# 运行特定测试
pytest tests/test_ocr.py -v
pytest tests/test_rule_engine.py -v

# 生成覆盖率报告
pytest --cov=app tests/ --cov-report=html
```

## 性能优化

### OCR优化
- 图像预处理（去噪、纠偏、增强）
- 批量处理支持
- GPU加速（可选）

### 数据库优化
- 索引优化
- 连接池配置
- 分区表（大数据量）

### 缓存策略
- Redis缓存常用规则
- 发票验证结果缓存
- 会话缓存

## 安全特性

- ✅ JWT身份认证
- ✅ RBAC权限控制
- ✅ 敏感数据加密
- ✅ 操作审计日志
- ✅ HTTPS传输加密
- ✅ 文件类型白名单
- ✅ 上传文件大小限制

## 监控与运维

### 健康检查
```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/stats
```

### 日志查看
```bash
# Docker方式
docker-compose logs -f backend

# 系统服务方式
journalctl -u expense-audit -f
```

### 备份恢复
```bash
# 数据库备份
pg_dump $DATABASE_URL > backup.sql

# 数据恢复
psql $DATABASE_URL < backup.sql
```

## 贡献指南

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 许可证

[MIT License](LICENSE)

## 联系方式

- **项目主页**: https://github.com/company/expense-audit-agent
- **问题反馈**: https://github.com/company/expense-audit-agent/issues
- **技术支持**: support@company.com

## 致谢

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) - OCR引擎
- [FastAPI](https://fastapi.tiangolo.com/) - Web框架
- [Tailwind CSS](https://tailwindcss.com/) - UI框架

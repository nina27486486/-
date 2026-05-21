# 企业财务报销单智能审核Agent系统 - 部署文档

## 1. 系统部署要求

### 1.1 硬件要求

| 组件 | 最低配置 | 推荐配置 | 说明 |
|------|----------|----------|------|
| CPU | 4核 | 8核+ | OCR识别需要较强CPU |
| 内存 | 8GB | 16GB+ | 大模型加载需要较多内存 |
| 存储 | 50GB SSD | 100GB+ SSD | 存储发票图片和数据库 |
| GPU | 可选 | NVIDIA GPU 8GB+ | 加速OCR和NLP推理 |

### 1.2 软件要求

- **操作系统**: Linux (Ubuntu 20.04+ / CentOS 7+) 或 Windows Server 2019+
- **Python**: 3.9 - 3.11
- **Node.js**: 18+ (前端构建)
- **Docker**: 20.10+ (容器化部署)
- **Docker Compose**: 2.0+ (编排)

## 2. 部署方式

### 方式一：Docker Compose部署（推荐）

#### 2.1 准备工作

```bash
# 克隆代码仓库
git clone <repository-url>
cd expense-audit-agent

# 创建环境配置文件
cp config/.env.example config/.env

# 编辑环境配置
vim config/.env
```

#### 2.2 环境配置示例

```env
# 应用配置
DEBUG=false
ENVIRONMENT=production
SECRET_KEY=your-secure-secret-key-change-this

# 数据库配置
DATABASE_URL=postgresql+asyncpg://postgres:your-password@db:5432/expense_audit
REDIS_URL=redis://redis:6379/0

# OCR配置
OCR_USE_GPU=false
OCR_MIN_CONFIDENCE=0.85

# LLM配置（可选）
LLM_API_URL=http://your-llm-server:8000/v1
LLM_API_KEY=your-api-key

# 财务规则配置
MAX_SINGLE_AMOUNT=50000
MAX_DAILY_AMOUNT=100000
REIMBURSEMENT_DEADLINE_DAYS=90

# 外部服务
TAX_VERIFY_ENABLED=false
TAX_VERIFY_API_URL=https://fpcy.einv-china.com.cn/
```

#### 2.3 启动服务

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f backend

# 停止服务
docker-compose down

# 完全清理（包括数据卷）
docker-compose down -v
```

#### 2.4 Docker Compose配置

```yaml
version: '3.8'

services:
  # PostgreSQL数据库
  db:
    image: postgres:15-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: ${DB_PASSWORD:-postgres}
      POSTGRES_DB: expense_audit
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Redis缓存
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    ports:
      - "6379:6379"
    command: redis-server --appendonly yes

  # 对象存储
  minio:
    image: minio/minio:latest
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: ${MINIO_PASSWORD:-minioadmin}
    volumes:
      - minio_data:/data
    ports:
      - "9000:9000"
      - "9001:9001"
    command: server /data --console-address ":9001"

  # 后端服务
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    environment:
      - DATABASE_URL=postgresql+asyncpg://postgres:${DB_PASSWORD:-postgres}@db:5432/expense_audit
      - REDIS_URL=redis://redis:6379/0
    volumes:
      - ./uploads:/app/uploads
      - ./models:/app/models
    ports:
      - "8000:8000"
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    restart: unless-stopped

  # 前端服务
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "80:80"
    depends_on:
      - backend
    restart: unless-stopped

  # Nginx反向代理
  nginx:
    image: nginx:alpine
    ports:
      - "443:443"
    volumes:
      - ./config/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/nginx/ssl:ro
    depends_on:
      - backend
      - frontend
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:
  minio_data:
```

### 方式二：手动部署

#### 2.1 安装依赖

```bash
# 安装Python依赖
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

pip install -r requirements.txt

# 下载PaddleOCR模型
python -c "
from paddleocr import PaddleOCR
ocr = PaddleOCR(download_model=True)
"
```

#### 2.2 配置数据库

```bash
# 安装PostgreSQL
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install postgresql-15

# 创建数据库
sudo -u postgres psql -c "CREATE DATABASE expense_audit;"
sudo -u postgres psql -c "CREATE USER expense_user WITH PASSWORD 'your-password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE expense_audit TO expense_user;"

# 运行迁移
alembic upgrade head
```

#### 2.3 启动服务

```bash
# 启动后端
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# 或使用gunicorn
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

#### 2.4 前端部署

```bash
# 构建前端
cd frontend
npm install
npm run build

# 部署到Nginx
sudo cp -r dist/* /var/www/html/
```

## 3. 系统配置

### 3.1 Nginx配置

```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    # 重定向到HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL证书
    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    
    # 前端静态文件
    location / {
        root /var/www/html;
        try_files $uri $uri/ /index.html;
    }
    
    # API代理
    location /api/ {
        proxy_pass http://localhost:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 文件上传大小限制
        client_max_body_size 50M;
    }
    
    # 上传文件访问
    location /uploads/ {
        alias /app/uploads/;
        expires 30d;
    }
}
```

### 3.2 系统服务配置（systemd）

```ini
# /etc/systemd/system/expense-audit.service
[Unit]
Description=Expense Audit Agent Backend
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=expense
WorkingDirectory=/opt/expense-audit/backend
Environment=PATH=/opt/expense-audit/backend/venv/bin
EnvironmentFile=/opt/expense-audit/config/.env
ExecStart=/opt/expense-audit/backend/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启用服务：
```bash
sudo systemctl daemon-reload
sudo systemctl enable expense-audit
sudo systemctl start expense-audit
sudo systemctl status expense-audit
```

## 4. 监控与日志

### 4.1 日志配置

```python
# 日志轮转配置 /etc/logrotate.d/expense-audit
/opt/expense-audit/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 644 expense expense
    sharedscripts
    postrotate
        systemctl reload expense-audit
    endscript
}
```

### 4.2 Prometheus监控

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'expense-audit'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: /metrics
    scrape_interval: 15s
```

### 4.3 健康检查

```bash
# 系统健康检查脚本
curl -f http://localhost:8000/health || exit 1
curl -f http://localhost:8000/api/v1/stats || exit 1
```

## 5. 备份与恢复

### 5.1 数据库备份

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/expense-audit"
DATE=$(date +%Y%m%d_%H%M%S)

# 备份数据库
pg_dump -h localhost -U postgres expense_audit > $BACKUP_DIR/db_$DATE.sql

# 备份上传文件
tar -czf $BACKUP_DIR/uploads_$DATE.tar.gz /app/uploads

# 保留最近30天备份
find $BACKUP_DIR -name "*.sql" -mtime +30 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete
```

### 5.2 数据恢复

```bash
# 恢复数据库
psql -h localhost -U postgres expense_audit < db_backup.sql

# 恢复上传文件
tar -xzf uploads_backup.tar.gz -C /
```

## 6. 性能优化

### 6.1 OCR优化

```python
# 启用GPU加速（如果有NVIDIA GPU）
OCR_USE_GPU=true

# 调整批处理大小
OCR_BATCH_SIZE=8

# 模型量化
# 使用INT8量化模型减少内存占用
```

### 6.2 数据库优化

```sql
-- 创建索引
CREATE INDEX idx_expense_status ON expense_reports(status);
CREATE INDEX idx_expense_user ON expense_reports(user_id);
CREATE INDEX idx_expense_date ON expense_reports(submit_date);
CREATE INDEX idx_invoice_expense ON invoices(expense_id);

-- 分区表（大数据量时）
CREATE TABLE expense_reports_2024 PARTITION OF expense_reports
    FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

### 6.3 缓存配置

```python
# Redis缓存配置
REDIS_CACHE_TTL = 3600  # 1小时

# 常用规则缓存
RULE_CACHE_KEY = "financial_rules"
RULE_CACHE_TTL = 86400  # 24小时
```

## 7. 安全加固

### 7.1 防火墙配置

```bash
# 开放必要端口
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 7.2 安全头配置

```python
# 添加安全中间件
app.add_middleware(
    SecurityHeadersMiddleware,
    headers={
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    }
)
```

### 7.3 数据加密

```python
# 敏感字段加密
from cryptography.fernet import Fernet

cipher = Fernet(ENCRYPTION_KEY)
encrypted = cipher.encrypt(sensitive_data.encode())
decrypted = cipher.decrypt(encrypted).decode()
```

## 8. 故障排查

### 8.1 常见问题

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| OCR识别失败 | 模型未下载 | 运行模型下载脚本 |
| 数据库连接失败 | 配置错误 | 检查DATABASE_URL |
| 内存不足 | 并发过高 | 减少worker数量 |
| 上传失败 | 权限问题 | 检查uploads目录权限 |

### 8.2 调试命令

```bash
# 查看服务日志
journalctl -u expense-audit -f

# 检查数据库连接
psql $DATABASE_URL -c "SELECT 1"

# 测试OCR引擎
python -c "from app.services.ocr import get_ocr_engine; get_ocr_engine()"

# 检查端口占用
netstat -tlnp | grep 8000
```

## 9. 升级维护

### 9.1 版本升级

```bash
# 1. 备份数据
./backup.sh

# 2. 拉取新版本
git pull origin main

# 3. 更新依赖
pip install -r requirements.txt --upgrade

# 4. 运行迁移
alembic upgrade head

# 5. 重启服务
sudo systemctl restart expense-audit
```

### 9.2 回滚方案

```bash
# 1. 停止服务
sudo systemctl stop expense-audit

# 2. 恢复代码
git reset --hard <previous-version>

# 3. 恢复数据库
psql $DATABASE_URL < backup.sql

# 4. 重启服务
sudo systemctl start expense-audit
```

## 10. 联系支持

- **技术支持**: support@company.com
- **文档地址**: https://docs.company.com/expense-audit
- **问题反馈**: https://github.com/company/expense-audit-agent/issues

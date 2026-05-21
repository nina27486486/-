# 本地部署指南（无需 Docker）

## 环境要求

- Python 3.9 - 3.11
- Node.js 18+ （可选，用于前端开发服务器）
- PostgreSQL 14+ （或 SQLite 用于测试）
- Redis 6+ （可选，用于缓存）

## 快速开始

### 1. 安装 Python 依赖

```powershell
# 进入后端目录
cd backend

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
.\venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置数据库

#### 方案 A: 使用 SQLite（快速测试）

修改 `backend/app/core/config.py`：

```python
DATABASE_URL = "sqlite+aiosqlite:///./expense_audit.db"
```

#### 方案 B: 使用 PostgreSQL（生产推荐）

1. 安装 PostgreSQL
2. 创建数据库：

```sql
CREATE DATABASE expense_audit;
CREATE USER expense_user WITH PASSWORD 'your-password';
GRANT ALL PRIVILEGES ON DATABASE expense_audit TO expense_user;
```

### 3. 配置环境变量

创建 `backend/.env` 文件：

```env
DEBUG=true
ENVIRONMENT=development
SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite+aiosqlite:///./expense_audit.db
REDIS_URL=redis://localhost:6379/0
OCR_USE_GPU=false
UPLOAD_DIR=./uploads
```

### 4. 初始化数据库

```powershell
# 在 backend 目录下
python -c "
import asyncio
from app.db.session import init_db
asyncio.run(init_db())
print('Database initialized!')
"
```

### 5. 启动后端服务

```powershell
# 在 backend 目录下，确保虚拟环境已激活
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端服务将在 http://localhost:8000 启动
API 文档：http://localhost:8000/docs

### 6. 启动前端

#### 方案 A: 直接打开 HTML 文件

直接用浏览器打开 `frontend/index.html` 文件即可。

#### 方案 B: 使用 Python 简易服务器

```powershell
# 在 frontend 目录下
cd frontend
python -m http.server 3000
```

前端将在 http://localhost:3000 启动

#### 方案 C: 使用 Node.js

```powershell
# 在 frontend 目录下
cd frontend
npm install -g live-server
live-server --port=3000
```

## 验证安装

### 测试后端 API

```powershell
# 测试健康检查
curl http://localhost:8000/health

# 测试 API
curl http://localhost:8000/api/v1/stats
```

### 测试前端

打开浏览器访问 http://localhost:3000

## 常见问题

### 1. 缺少 PaddleOCR 模型

首次运行时，PaddleOCR 会自动下载模型文件。如果下载失败：

```powershell
# 手动下载模型
python -c "
from paddleocr import PaddleOCR
ocr = PaddleOCR(download_model=True, lang='ch')
"
```

### 2. 端口被占用

如果 8000 或 3000 端口被占用：

```powershell
# 后端使用其他端口
uvicorn app.main:app --reload --port 8080

# 前端使用其他端口
python -m http.server 8081
```

### 3. CORS 错误

修改 `backend/app/core/config.py` 中的 CORS 配置：

```python
BACKEND_CORS_ORIGINS = ["*"]  # 开发环境允许所有来源
```

### 4. 文件上传失败

确保 uploads 目录存在：

```powershell
mkdir backend/uploads
```

## 生产环境部署建议

### Windows 服务部署

使用 NSSM 将后端部署为 Windows 服务：

```powershell
# 安装 NSSM
choco install nssm

# 创建服务
nssm install ExpenseAuditBackend
# 设置路径为: C:\path\to\backend\venv\Scripts\python.exe
# 参数为: -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# 工作目录为: C:\path\to\backend

# 启动服务
nssm start ExpenseAuditBackend
```

### 使用 Nginx 反向代理

```nginx
server {
    listen 80;
    server_name localhost;
    
    location / {
        root C:/path/to/frontend;
        index index.html;
    }
    
    location /api/ {
        proxy_pass http://localhost:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## 开发模式

### 热重载开发

```powershell
# 终端 1: 启动后端
cd backend
.\venv\Scripts\activate
uvicorn app.main:app --reload

# 终端 2: 启动前端
cd frontend
python -m http.server 3000
```

### 调试模式

```powershell
# 设置调试环境变量
$env:DEBUG = "true"
$env:LOG_LEVEL = "DEBUG"

# 启动服务
uvicorn app.main:app --reload --log-level debug
```

## 性能优化

### 1. 使用 Gunicorn（多进程）

```powershell
pip install gunicorn
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

### 2. 启用 Redis 缓存

安装 Redis for Windows：

```powershell
# 使用 chocolatey
choco install redis-64

# 启动 Redis
redis-server
```

### 3. 数据库连接池

在 `config.py` 中调整：

```python
DATABASE_POOL_SIZE = 20
DATABASE_MAX_OVERFLOW = 10
```

@echo off
chcp 65001 >nul
echo ==========================================
echo  财务报销单智能审核系统 - 快速启动脚本
echo ==========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.9-3.11
    pause
    exit /b 1
)

echo [1/5] 检测到 Python 版本:
python --version
echo.

REM 进入后端目录
cd backend

REM 创建虚拟环境（如果不存在）
if not exist "venv" (
    echo [2/5] 创建虚拟环境...
    python -m venv venv
    if errorlevel 1 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
) else (
    echo [2/5] 虚拟环境已存在
)

REM 激活虚拟环境
echo [3/5] 激活虚拟环境...
call venv\Scripts\activate

REM 安装依赖
echo [4/5] 安装/更新依赖...
pip install -q -r requirements.txt
if errorlevel 1 (
    echo [错误] 安装依赖失败
    pause
    exit /b 1
)

REM 创建必要目录
if not exist "uploads" mkdir uploads
if not exist "logs" mkdir logs

REM 初始化数据库
echo [5/5] 初始化数据库...
python -c "import asyncio; from app.db.session import init_db; asyncio.run(init_db()); print('数据库初始化完成')"

echo.
echo ==========================================
echo  启动服务...
echo ==========================================
echo.
echo 后端 API 将运行在: http://localhost:8000
echo API 文档地址: http://localhost:8000/docs
echo.
echo 按 Ctrl+C 停止服务
echo.

REM 启动后端服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

pause

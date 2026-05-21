@echo off
chcp 65001 >nul
echo ==========================================
echo  财务报销单智能审核系统 - 前端启动脚本
echo ==========================================
echo.

cd frontend

echo 启动前端服务器...
echo 前端将运行在: http://localhost:8080
echo.
echo 按 Ctrl+C 停止服务
echo.

REM 使用 Python 启动简易 HTTP 服务器
python -m http.server 8080

pause

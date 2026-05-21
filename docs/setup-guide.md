# 环境准备指南

## 问题说明

您的系统目前缺少运行本系统所需的软件环境：
- ❌ Docker / Docker Compose
- ❌ Python 3.9+

## 解决方案

### 方案一：安装 Python（推荐，最简单）

#### 1. 下载 Python

访问官方下载页面：
- https://www.python.org/downloads/windows/
- 下载 Python 3.11.x（最新稳定版）

#### 2. 安装步骤

1. 运行下载的安装程序
2. **重要**：勾选 "Add Python to PATH"
3. 选择 "Install Now"
4. 等待安装完成

#### 3. 验证安装

打开 PowerShell 或 CMD：

```powershell
python --version
# 应显示: Python 3.11.x

pip --version
# 应显示 pip 版本
```

#### 4. 启动系统

```powershell
# 进入项目目录
cd C:\Users\nina\Desktop\github\expense-audit-agent

# 双击运行启动脚本
start.bat
```

---

### 方案二：安装 Docker Desktop

#### 1. 下载 Docker Desktop

访问：
- https://www.docker.com/products/docker-desktop
- 下载 Windows 版本

#### 2. 安装要求

- Windows 10/11 专业版或企业版（支持 Hyper-V/WSL2）
- 或 Windows 10/11 家庭版（需要 WSL2）
- 至少 4GB 内存

#### 3. 安装步骤

1. 运行安装程序
2. 按提示完成安装
3. 重启电脑
4. 启动 Docker Desktop
5. 等待 Docker 启动完成（状态栏图标停止闪烁）

#### 4. 验证安装

```powershell
docker --version
docker-compose --version
```

#### 5. 启动系统

```powershell
cd C:\Users\nina\Desktop\github\expense-audit-agent

docker-compose up -d
```

---

### 方案三：使用在线演示（无需安装）

如果您只是想了解系统功能，可以：

1. 查看项目文档和代码结构
2. 阅读架构设计文档
3. 查看前端界面代码（frontend/index.html）

---

## 快速检查清单

运行以下命令检查环境：

```powershell
# 检查 Python
python --version

# 检查 pip
pip --version

# 检查 Docker（可选）
docker --version
docker-compose --version
```

如果以上命令都返回版本号，说明环境已准备好！

---

## 常见问题

### Q: 安装 Python 时忘记勾选 "Add to PATH"

**解决**：重新运行安装程序，选择 "Modify"，勾选 "Add Python to environment variables"

### Q: pip 命令找不到

**解决**：
```powershell
python -m ensurepip --upgrade
python -m pip install --upgrade pip
```

### Q: 端口被占用

**解决**：
```powershell
# 查找占用 8000 端口的进程
netstat -ano | findstr :8000

# 结束进程（将 <PID> 替换为实际进程ID）
taskkill /PID <PID> /F
```

### Q: 虚拟环境创建失败

**解决**：
```powershell
# 手动安装 virtualenv
pip install virtualenv

# 使用 virtualenv 创建
virtualenv venv
```

---

## 安装完成后

1. **启动后端**：双击 `start.bat` 或在 PowerShell 中运行
2. **启动前端**：双击 `start-frontend.bat` 或在新窗口中运行
3. **访问系统**：
   - 前端：http://localhost:8080
   - API 文档：http://localhost:8000/docs

---

## 需要帮助？

如果遇到问题，请检查：

1. Python 是否正确安装并添加到 PATH
2. 是否以管理员身份运行 PowerShell（某些情况需要）
3. 防火墙是否阻止了端口访问
4. 查看详细文档：[本地部署指南](./local-deployment.md)

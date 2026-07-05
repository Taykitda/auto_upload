FROM python:3.11-slim

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# 安装基础系统工具
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 复制依赖文件并安装 Python 库
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 安装 Playwright 浏览器及其系统依赖 (仅 Chromium)
RUN playwright install --with-deps chromium

# 复制项目代码
COPY . .

# 暴露 FastAPI 服务端口
EXPOSE 8008

# 启动命令
CMD ["python", "app/server.py"]

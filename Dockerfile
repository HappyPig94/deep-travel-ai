# 深度游 AI —— v1.1 服务化镜像
#
# 这个文件就是"集装箱的图纸"：它告诉 Docker 怎么把
# "一个干净的 Linux + Python + 你的依赖 + 你的代码" 打成镜像。
# 别人拿到镜像，一条命令就能跑，不用配任何环境。

# 第 1 行：起点。官方精简版 Python 3.13（约 120MB，比完整版小一半）
FROM python:3.13-slim

# 环境变量：
# PYTHONUNBUFFERED=1  让 print 立刻输出，不然容器日志会"憋着"，排错时看不见
# PYTHONDONTWRITEBYTECODE=1  不生成 .pyc 缓存文件，镜像更干净
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 容器里的工作目录。后面所有命令都在 /app 下执行
WORKDIR /app

# 关键顺序：先只拷依赖清单，再装依赖。
# 这样只要你没改 requirements.txt，这一层就能复用缓存，
# 改代码时不用重新装一遍依赖（打包从几分钟变成几秒）。
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 再拷全部代码。放在装依赖之后，是为了让"改代码"不会让"装依赖"这层失效
COPY . .

# 声明容器会监听 8000 端口（只是文档作用，实际端口靠运行时 -p 映射）
EXPOSE 8000

# 容器启动时执行的命令。
# 注意 --host 0.0.0.0：容器内的服务必须监听所有网卡，
# 否则外面（宿主机）连不进来——这是新手最常踩的坑。
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]

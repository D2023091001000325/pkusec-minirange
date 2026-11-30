# MiniRange 多架构容器构建（信创适配：amd64 + arm64/飞腾麒麟向）
# 用法：
#   docker buildx build --platform linux/amd64,linux/arm64 -t minirange .
#   （单平台本机验证：docker build -t minirange . ）
# 说明：
#   - 基础镜像 python:3.12-slim 双架构均有官方 manifest，无需分架构写 FROM
#   - 依赖走清华源加速国内构建；arm64 侧 wheel 覆盖不全时回退源码编译由 pip 自动处理
#   - 镜像内置全部源码与依赖，容器内可直接跑 sim(dry-run)/eval/sbom/tests，
#     真容器拓扑仍由宿主机 docker SDK 编排（本镜像被 launch.py 当作节点镜像亦可，
#     只需把 sim/topology.yaml 的 image 换成 minirange 并加 Python 命令）

FROM docker.m.daocloud.io/library/python:3.12-slim

# 国内构建加速（按需注释）
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

WORKDIR /app

# 先装依赖（利用层缓存：源码变动不触发依赖重装）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 再拷源码
COPY . .

# 默认动作：跑全部单元测试（17 项），作为镜像自检
CMD ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]

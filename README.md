# pkusec-minirange
MiniRange: Lightweight ICS Cyber Range on Domestic OS (Kylin) | Network Simulation, LLM Security Eval, SBOM Scanning with multi-arch (amd64/arm64) support for hackathon &amp; grad interview.

# MiniRange (pkusec-minirange)

轻量化信创工控网络靶场原型（Lightweight ICS Cyber Range on Domestic OS）

## 核心特性
- 🛡️ 工控网络仿真：基于 Docker 的工控三节点拓扑，支持场景编排与流量回放
- 🤖 大模型安全评测：自建工控数据集，多模型并发评测（准确率/时延/幻觉率）
- 🔍 开源供应链安全：递归依赖解析 + CVE 关联，自动生成 SBOM 报告
- 🐉 国产化适配：Docker Buildx 多架构（amd64/arm64），麒麟 V10 全链路验证

## 技术栈
Python · Docker · Docker Compose · Buildx · QEMU · Kylin OS

## 项目背景
为 2027 重庆雾客松 AI 黑客松开发，同时作为考研复试（反向调剂电子六所 081200）工程能力证明。将 408 核心知识（OS 进程同步/计组指令集/数据结构/计网）落地于工程实践。

## 快速开始
\`\`\`bash
git clone https://github.com/你的用户名/pkusec-minirange.git
cd pkusec-minirange
docker buildx build --platform linux/amd64,linux/arm64 -t minirange .
\`\`\`

## 文档
- [xc-report.md](./xc-report.md)：麒麟适配踩坑报告
- [pitfall.md](./pitfall.md)：三大工程难点与解决方案

## License
MIT

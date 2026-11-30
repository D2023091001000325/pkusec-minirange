# web/ 可视化（现场队友补）

本目录预留给现场盲组补齐的可视化层。骨架约定如下，拿到文件即可开工。

## 数据契约（只读，不反向写）

| 数据源 | 路径 | 内容 |
|---|---|---|
| 拓扑 | `sim/topology.yaml` | nodes/network/edges/traffic |
| 仿真日志 | `sim/logs/*.log` | 每节点一个文本日志 |
| 评测明细 | `eval/results/latest.jsonl` | 每条：model/correct/coverage/latency_ms/output |
| 评测报告 | `eval/results/report.md` + `radar.svg` | 对比表 + 三轴雷达 |
| SBOM | `sbom/out/sbom.json` / `sbom.csv` | 依赖树 + purl |
| CVE 标注 | `sbom/out/cve-report.csv` | package/version/cve/cvss |

## 最小交付（建议）

1. 一张拓扑图（读 topology.yaml 渲染节点与边）；
2. 一张评测雷达图（直接内嵌 `eval/results/radar.svg` 或重绘）；
3. 一页 SBOM 表格（读 sbom.csv，CVE 行标红）。

## 技术建议

- 零依赖优先：纯 HTML + 少量 JS 读取静态 JSON（双击即开）；
- 或 Streamlit 单页（`pip install streamlit`，`streamlit run web/app.py`）。

## 当前状态

占位页 `index.html` 可直接打开，展示数据契约与占位说明——替换为真实图表即完成本方向补件。

> AI生成

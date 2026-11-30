# MiniRange：面向工控安全的轻量化网络靶场原型

> 一句话定位：一个跑在国产信创底座上的轻量化网络靶场最小原型，用大模型做智能评测与告警归因，带开源供应链清点与无人节点接入。
>
> 对齐研究生统考11408电子六所 / 十五所六个方向：④智能自主网络仿真验证（主干）、⑤大模型评测关键技术、⑧开源软件供应链、⑩⑪国产化算力/国产操作系统、⑫无人系统（可选）。

---

## 一、问题

工控/关基安全场景长期缺少**轻量化、可复算**的仿真验证环境：

- 传统 CTF 靶场只提供漏洞练习环境，缺少「仿真 → 采集 → 评测 → 供应链清点 → 国产化适配」的完整闭环；
- 工控协议（Modbus / S7comm / DNP3 等）普遍缺乏鉴权与完整性保护，但真实环境不允许直接攻防试验；
- 大模型进入安全运营后，「告警归因准不准、快不快、会不会幻觉」缺少可重复的评测口径；
- 开源组件供应链风险（依赖混淆、CVE 传播）需要可落地的 SBOM 清点手段；
- 信创替代要求整套工具能在麒麟 / 飞腾环境跑通，而不是只在 x86 开发机上跑通。

本仓库用一个最小原型回答上述五个问题，每个问题对应六所六方向中的一块。

## 二、方案

核心设计：**配置驱动 + 规则在前模型在后 + 一条命令可复算**。

```
pkusec-minirange/
├── README.md              # 问题-方案-难点-结果-局限（本文件）
├── requirements.txt       # 依赖锁定
├── docs/
│   ├── arch.md            # 架构图（一页）
│   ├── pitfall.md         # 三个坑+解法（复试口述底稿）
│   └── xc-report.md       # 国产化适配报告（麒麟环境，骨架+记录模板）
├── sim/                   # ① 仿真骨架 ← 方向④
│   ├── topology.yaml      #   场景编排（nodes/network/edges/traffic 四类字段）
│   ├── launch.py          #   起容器节点（Docker SDK，支持 --dry-run）
│   └── traffic.py         #   流量回放（骨架阶段只打印命令，留 --exec 接口）
├── eval/                  # ② 大模型评测 ← 方向⑤
│   ├── dataset/
│   │   ├── build.py       #   评测集生成器（50 条，可复算）
│   │   └── sec_eval.jsonl #   网安问答 25 + 告警归因 25
│   ├── run.py             #   批量跑+判分（mock 离线 / openai 兼容 API，令牌桶+重试）
│   └── report.py          #   对比表 + 雷达图（SVG，零额外依赖）
├── sbom/                  # ③ 供应链清点 ← 方向⑧
│   ├── scan.py            #   依赖树解析（requirements.txt / pip freeze）
│   ├── cve.py             #   CVE 关联（离线演示库，可扩展 OSV/NVD）
│   ├── cve_db.json        #   离线 CVE 演示库
│   └── sample/            #   vulnerable 样例（用于演示检出）
├── node_uv/               # ④ 无人节点（可选）← 方向⑫
│   ├── README.md          #   接入约定
│   └── telemetry.py       #   假无人节点：UDP JSON 遥测
├── web/                   # 可视化（现场队友补）
│   └── README.md          #   接口约定
├── tests/                 # 单元测试（unittest，零额外依赖）
│   ├── test_topology.py
│   ├── test_eval.py
│   └── test_sbom.py
└── pcaps/
    ├── make_demo_pcap.py  # 10 包合成 pcap 生成器（可复算）
    └── demo.pcap          # 合成流量样本（无真实攻击）
```

### 六方向 → 最小件映射

| 方向 | 最小件 | 命令 |
|---|---|---|
| ④ 智能自主网络仿真验证 | 容器化三节点场景 + 流量回放 | `python sim/launch.py` |
| ⑤ 大模型评测关键技术 | 50 条评测集 + 双模型对比 + 准确率/P95/幻觉率 | `python eval/run.py --provider mock --models mock-a,mock-b` |
| ⑧ 开源软件供应链 | 依赖树 + CVE 标注 SBOM | `python sbom/scan.py` + `python sbom/cve.py` |
| ⑩⑪ 国产化算力/操作系统 | 麒麟环境跑通 + 适配报告 | 见 `docs/xc-report.md` |
| ⑫ 无人系统（可选） | 假无人节点 UDP 遥测接入 | `python node_uv/telemetry.py` |

## 三、难点

三个核心坑与解法（完整版见 `docs/pitfall.md`，复试口述底稿同源）：

1. **并发评测限流**：多模型批量请求触发 API 限流与成本失控 → 令牌桶（`eval/run.py: TokenBucket`）+ 指数退避重试，把「失败一次重跑全量」变成「失败单条重试」；
2. **判分一致性**：自由文本判分口径漂移 → 固定 Prompt 模板（temperature=0）+ 关键词覆盖率判分 + 人工抽检标注替补（`eval/manual_flags.csv`），保证跨模型可比、可复现；
3. **麒麟编译差异**：ARM 架构下部分 Python 依赖缺少预编译轮子 → 容器多阶段构建 + 依赖版本锁定 + 差异逐条记录（`docs/xc-report.md`），不做新功能，只做「能跑 + 报告」。

## 四、结果

### 验收标准（1.10 止）

`git clone` 后三条命令能跑出「仿真日志 + 评测报告 + SBOM 表」；麒麟环境也能跑。达不到就砍 `node_uv/`，保前三个。

### 快速开始（三条命令）

```bash
# 0) 环境（Python 3.10+；如需真起容器，安装并启动 Docker）
pip install -r requirements.txt

# 注：Docker Hub 直连受限时，用国内镜像拉基础镜像并重 tag：
#   docker pull docker.m.daocloud.io/library/alpine:3.19
#   docker tag  docker.m.daocloud.io/library/alpine:3.19  alpine:3.19

# 1) 仿真日志：起三节点（无 Docker 时先用 --dry-run 校验拓扑）
python sim/launch.py --dry-run          # 校验 topology.yaml
python sim/launch.py                    # 真起容器：回车后导出 sim/logs/*.log

# 2) 评测报告：mock 离线双模型对比（零网络依赖，可复算）
python eval/run.py --provider mock --models mock-a,mock-b
python eval/report.py                   # 输出 eval/results/report.md + radar.svg

# 3) SBOM 表：依赖树 + CVE 标注
python sbom/scan.py                     # 产出 sbom/out/sbom.json / sbom.csv
python sbom/cve.py --from-sbom sbom/out/sbom.json
```

### 产物清单

| 产物 | 路径 | 说明 |
|---|---|---|
| 仿真日志 | `sim/logs/*.log` | 每个节点一份，回车停止时落盘 |
| 评测明细 | `eval/results/latest.jsonl` | 每条：模型、判分、覆盖率、时延、输出 |
| 评测报告 | `eval/results/report.md` + `radar.svg` | 对比表 + 三轴雷达（准确率/低时延/低幻觉） |
| SBOM | `sbom/out/sbom.json` / `sbom.csv` | 依赖树 + purl |
| CVE 报告 | `sbom/out/cve-report.csv` | 带 CVE 标注（离线演示库） |
| 适配报告 | `docs/xc-report.md` | 麒麟环境跑通记录（骨架待现场补） |

### 当前仓库状态（如实）

- ✅ `sim/`：**真容器拉起已验证**（2026-11-30，Docker Desktop 29.9.3 / WSL2）：`python sim/launch.py` 三节点同桥起、互通 0% 丢包、回车导出心跳日志；`--dry-run` 无 Docker 可用；
- ✅ `eval/`：`--provider mock` 全离线可跑（本仓库演示数据可复算）；`--provider openai` 接任意 OpenAI 兼容端点；
- ✅ `sbom/`：requirements/pip freeze 解析、离线 CVE 关联、样例检出全部可用；
- ✅ `node_uv/`：UDP 遥测已验证送达检测机容器（容器侧发包）；宿主机直发容器桥 IP 受 Docker Desktop/WSL2 限制，见 `node_uv/README.md` 注意事项；
- ✅ `traffic.py`：骨架打印模式可用；`--exec` 真回放需容器内安装 tcpreplay（当前环境 Alpine CDN 受限未验），入口已留；
- 🟡 `docs/xc-report.md`：麒麟环境实测表待现场补（结构性文档已就位）；
- 🟡 `web/`：可视化留给现场队友（接口约定已写好）。

### 测试

```bash
python -m unittest discover -s tests -v
```

## 五、局限

- **仅授权本地靶场仿真，无真实公网攻击**——所有流量为合成样本（`pcaps/make_demo_pcap.py` 生成的 10 包），不针对任何真实目标；
- **评测集规模有限**：50 条（25 问答 + 25 告警归因），结论用于口径演示与流程验证，不用于统计显著性的模型排名；
- **仿真节点数量较少**：3 节点拓扑（靶机/攻击机/检测机），扩链编排是后续工作；
- **供应链扫描仅支持 Python 依赖**（requirements / pip freeze），多语言与镜像层扫描为扩展点；
- **CVE 库为离线演示库**（8 条真实编号），生产使用需对接 OSV/NVD 实时源（`cve.py --live` 预留接口）；
- **国产化仅完成基础适配流程**，性能调优与深度兼容性验证待麒麟真机环境补齐（见 `docs/xc-report.md`）；
- **无人节点为简易原型**（UDP 遥测），ROS2/集群协同为扩展方向。

## 408 理论落地（复试扣题点）

| 课程 | 项目落点 |
|---|---|
| 计算机组成原理 | PKS 信创底座、飞腾 ARM 与 X86 指令集差异、国产化编译差异 |
| 操作系统 | Docker 容器（命名空间/隔离）、并发评测与令牌桶限流、进程资源调度 |
| 计算机网络 | 容器虚拟网桥、TCP 三次握手与流量回放、VLAN/网络隔离、DNS 隧道检测特征 |
| 数据结构 | 依赖树（SBOM）递归遍历、场景编排 DAG（topology.yaml edges）、邻接表拓扑 |

## 赛后待办

- [ ] 麒麟环境实测并填完 `docs/xc-report.md` 记录表
- [ ] `web/` 可视化补件（拓扑图 + 评测雷达图 + SBOM 表格页）
- [ ] `eval/` 评测集扩容至 100+ 条并保留人工抽检标注
- [ ] `sbom/cve.py` 对接 OSV 实时接口
- [ ] 打 tag `v1.0` 并录制 3 分钟 Demo 视频

> 2026-11-30生成

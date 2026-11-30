#!/usr/bin/env python3
# eval/report.py
"""评测报告：对比表（Markdown）+ 三轴雷达图（内联 SVG，零额外依赖）。

口径：
  - 准确率 = 关键词全部命中的比例；
  - P95 时延 = 尾部时延（毫秒）；
  - 幻觉率 = 人工抽检标注（eval/manual_flags.csv: id,hallucinated）优先；
             无标注时用代理指标「零覆盖率占比」，报告内明确标注。

用法：
  python eval/report.py                          # 读 eval/results/latest.jsonl
  python eval/report.py --results xxx.jsonl --manual-flags eval/manual_flags.csv
"""
import argparse
import csv
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
LATENCY_BUDGET_MS = 3000.0  # 时延归一化预算：≤3s 记满分区


def load_results(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_manual_flags(path):
    flags = {}
    path = pathlib.Path(path)
    if not path.exists():
        return flags
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                flags[row["id"]] = int(row["hallucinated"]) == 1
            except (KeyError, ValueError):
                continue
    return flags


def metrics_for(rows, manual_flags=None):
    by_model = {}
    for row in rows:
        by_model.setdefault(row["model"], []).append(row)
    metrics = {}
    for model, items in sorted(by_model.items()):
        valid = [r for r in items if not r["error"]]
        n = len(items)
        errors = n - len(valid)
        accuracy = sum(1 for r in valid if r["correct"]) / len(valid) if valid else 0.0
        latencies = sorted(r["latency_ms"] for r in valid)
        p95_value = 0.0
        if latencies:
            index = max(0, math.ceil(0.95 * len(latencies)) - 1)
            p95_value = latencies[index]
        if manual_flags:
            flagged = sum(1 for r in valid if manual_flags.get(r["id"]))
            halluc = flagged / len(valid) if valid else 0.0
            halluc_source = "人工抽检"
        else:
            zero = sum(1 for r in valid if r["coverage"] == 0.0)
            halluc = zero / len(valid) if valid else 0.0
            halluc_source = "代理指标（零覆盖率）"
        metrics[model] = {
            "n": n,
            "errors": errors,
            "accuracy": accuracy,
            "p95_ms": p95_value,
            "hallucination": halluc,
            "hallucination_source": halluc_source,
        }
    return metrics


def radar_svg(metrics, path, size=420):
    """三轴雷达：准确率 / 低时延 / 低幻觉。值越大越好（均为 0~1）。"""
    axes = ["准确率", "低时延", "低幻觉"]
    models = list(metrics.keys())
    colors = ["#1c2f4a", "#b79a4a", "#16a34a", "#9333ea", "#dc2626"]
    cx, cy = size / 2, size / 2
    radius = size * 0.32
    angles = [-math.pi / 2 + i * 2 * math.pi / 3 for i in range(3)]

    def point(angle, value):
        r = radius * max(0.0, min(1.0, value))
        return cx + r * math.cos(angle), cy + r * math.sin(angle)

    def fmt(value):
        return f"{value:.3f}".rstrip("0").rstrip(".") if value < 1 else "1"

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}">',
        f'<rect width="{size}" height="{size}" fill="#fbfaf7"/>',
        # 网格
    ]
    for level in (0.25, 0.5, 0.75, 1.0):
        pts = [point(a, level) for a in angles]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        svg.append(
            f'<polygon points="{poly}" fill="none" stroke="#d9dccb" stroke-width="1"/>'
        )
    for angle in angles:
        x, y = point(angle, 1.0)
        svg.append(
            f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" '
            f'stroke="#d9dccb" stroke-width="1"/>'
        )
    # 轴标签
    for angle, label in zip(angles, axes):
        x, y = point(angle, 1.18)
        svg.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
            f'font-size="13" fill="#1c2f4a" font-family="sans-serif">{label}</text>'
        )
    # 数据多边形
    for i, model in enumerate(models):
        m = metrics[model]
        values = [
            m["accuracy"],
            1.0 - min(1.0, m["p95_ms"] / LATENCY_BUDGET_MS),
            1.0 - m["hallucination"],
        ]
        pts = [point(a, v) for a, v in zip(angles, values)]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        color = colors[i % len(colors)]
        svg.append(
            f'<polygon points="{poly}" fill="{color}" fill-opacity="0.14" '
            f'stroke="{color}" stroke-width="2"/>'
        )
        for x, y in pts:
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>')
    # 图例
    for i, model in enumerate(models):
        color = colors[i % len(colors)]
        y = size - 18 - i * 18
        svg.append(f'<rect x="14" y="{y - 10}" width="10" height="10" fill="{color}"/>')
        svg.append(
            f'<text x="30" y="{y}" font-size="12" fill="#1e2c3c" '
            f'font-family="sans-serif">{model}</text>'
        )
    svg.append(
        '<text x="14" y="22" font-size="13" fill="#6b7a90" '
        'font-family="sans-serif">MiniRange 评测雷达（值越大越好）</text>'
    )
    svg.append("</svg>")
    pathlib.Path(path).write_text("\n".join(svg), encoding="utf-8")


def render_table(metrics):
    lines = [
        "| 模型 | 样本 | 错误 | 准确率 | P95 时延(ms) | 幻觉率 | 幻觉口径 |",
        "|---|---|---|---|---|---|---|",
    ]
    for model, m in metrics.items():
        lines.append(
            f"| {model} | {m['n']} | {m['errors']} | {m['accuracy']:.2%} | "
            f"{m['p95_ms']:.0f} | {m['hallucination']:.2%} | {m['hallucination_source']} |"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange 评测报告生成")
    parser.add_argument("--results", default=str(ROOT / "results" / "latest.jsonl"))
    parser.add_argument("--manual-flags", default=str(ROOT / "manual_flags.csv"))
    parser.add_argument("--out-dir", default=str(ROOT / "results"))
    args = parser.parse_args(argv)

    rows = load_results(args.results)
    if not rows:
        raise SystemExit(f"[error] 无评测结果：{args.results}（先跑 eval/run.py）")
    manual = load_manual_flags(args.manual_flags)
    metrics = metrics_for(rows, manual or None)

    outdir = pathlib.Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    table = render_table(metrics)
    report = (
        "# MiniRange 大模型评测报告\n\n"
        "> 口径：准确率 = 关键词全部命中比例；P95 = 尾部时延；"
        "幻觉率 = 人工抽检优先，缺省为「零覆盖率」代理指标。\n\n"
        f"{table}\n\n"
        "![radar](radar.svg)\n"
    )
    (outdir / "report.md").write_text(report, encoding="utf-8")
    radar_svg(metrics, outdir / "radar.svg")
    print(table)
    print(f"\n[out] {outdir / 'report.md'}")
    print(f"[out] {outdir / 'radar.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
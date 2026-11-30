#!/usr/bin/env python3
# sbom/cve.py
"""CVE 关联：对 SBOM 逐包匹配离线 CVE 库，输出带 CVE 标注的 SBOM 表。

说明：
  - 默认使用离线演示库 sbom/cve_db.json（8 条真实编号，以官方数据为准）；
  - --live 为扩展接口（对接 OSV/NVD 实时源），当前版本仅打印提示，不联网；
  - 版本比较优先用 packaging.version，缺失时退化为元组比较。

用法：
  python sbom/cve.py --from-sbom sbom/out/sbom.json
  python sbom/cve.py --from-sbom sbom/out/sbom.json --json sbom/out/sbom-annotated.json
"""
import argparse
import csv
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "cve_db.json"

try:
    from packaging.version import Version, InvalidVersion
except ImportError:  # pragma: no cover - packaging 在 requirements 中
    Version = None
    InvalidVersion = Exception


def parse_version(text):
    if not text:
        return None
    if Version is not None:
        try:
            return Version(str(text))
        except InvalidVersion:
            return None
    # 退化方案：只取数字前缀
    match = re.match(r"^\d+(?:\.\d+)*", str(text))
    if not match:
        return None
    return tuple(int(x) for x in match.group(0).split("."))


def version_in_range(version, affected):
    """affected 形如 ">=0,<5.1"。返回 bool；版本缺失返回 False。"""
    current = parse_version(version)
    if current is None:
        return False
    for clause in affected.split(","):
        clause = clause.strip()
        if not clause:
            continue
        for op in (">=", "<=", "==", ">", "<"):
            if clause.startswith(op):
                target = parse_version(clause[len(op):].strip())
                if target is None:
                    return False
                if Version is None:
                    a, b = tuple(map(int, str(current).split("."))), tuple(map(int, str(target).split(".")))
                else:
                    a, b = current, target
                ok = {
                    ">=": a >= b,
                    "<=": a <= b,
                    "==": a == b,
                    ">": a > b,
                    "<": a < b,
                }[op]
                if not ok:
                    return False
                break
        else:
            return False
    return True


def load_db(path=DEFAULT_DB):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def annotate(sbom, db):
    """给每个包挂 CVE 列表，返回 (annotated_sbom, rows)。"""
    db_by_package = {}
    for entry in db.get("cves", []):
        db_by_package.setdefault(entry["package"].lower(), []).append(entry)

    rows, annotated = [], []
    for pkg in sbom.get("packages", []):
        hits = []
        for entry in db_by_package.get(pkg["name"], []):
            if version_in_range(pkg.get("version"), entry["affected"]):
                hits.append(
                    {
                        "id": entry["id"],
                        "cvss": entry.get("cvss", ""),
                        "summary": entry.get("summary", ""),
                        "fixed": entry.get("fixed", ""),
                    }
                )
                rows.append(
                    {
                        "package": pkg["name"],
                        "version": pkg.get("version") or "",
                        "cve": entry["id"],
                        "cvss": entry.get("cvss", ""),
                        "fixed": entry.get("fixed", ""),
                        "summary": entry.get("summary", ""),
                    }
                )
        annotated.append({**pkg, "vulns": hits})

    result = {**sbom, "packages": annotated, "cveCount": len(rows)}
    return result, rows


def write_rows(rows, path):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["package", "version", "cve", "cvss", "fixed", "summary"])
        for row in rows:
            writer.writerow([row["package"], row["version"], row["cve"], row["cvss"], row["fixed"], row["summary"]])


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange CVE 关联")
    parser.add_argument("--from-sbom", default=str(ROOT / "out" / "sbom.json"))
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--out", default=str(ROOT / "out" / "cve-report.csv"))
    parser.add_argument("--json", default=str(ROOT / "out" / "sbom-annotated.json"))
    parser.add_argument("--live", action="store_true", help="预留：对接 OSV/NVD（当前不联网）")
    args = parser.parse_args(argv)

    if args.live:
        print("[notice] --live 接口预留：生产环境在此接入 OSV/NVD 实时数据源。")
    sbom_path = pathlib.Path(args.from_sbom)
    if not sbom_path.exists():
        raise SystemExit(f"[error] SBOM 不存在：{sbom_path}（先跑 sbom/scan.py）")
    sbom = json.loads(sbom_path.read_text(encoding="utf-8"))
    result, rows = annotate(sbom, load_db(args.db))

    pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.json).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_rows(rows, args.out)
    print(f"[ok] {len(rows)} CVE hits -> {args.out}")
    print(f"[ok] annotated sbom -> {args.json}")
    if rows:
        for row in rows:
            print(f"  - {row['package']} {row['version']} -> {row['cve']} (CVSS {row['cvss']}, fixed {row['fixed']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
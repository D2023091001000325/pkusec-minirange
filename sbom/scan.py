#!/usr/bin/env python3
# sbom/scan.py
"""开源供应链清点：依赖树解析 → SBOM（JSON + CSV）。

支持输入：requirements.txt / pip freeze 输出（格式一致）。
输出：sbom/out/sbom.json（SPDX-lite）、sbom/out/sbom.csv

用法：
  python sbom/scan.py                                  # 默认解析仓库 requirements.txt
  python sbom/scan.py --requirements sbom/sample/requirements-vuln.txt
  python sbom/scan.py --requirements requirements.txt --out-dir sbom/out
"""
import argparse
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
DEFAULT_REQUIREMENTS = REPO_ROOT / "requirements.txt"

SPEC_RE = re.compile(r"^(?P<name>[A-Za-z0-9._-]+)(?:\[(?P<extras>[^\]]+)\])?\s*(?P<spec>.*)$")


def parse_requirements(text):
    """解析 requirements 文本 → [{name, spec, version}]。

    跳过注释、空行、-r/-e/-c 指令与 URL 行。
    """
    packages = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        if line.startswith(("http://", "https://", "git+")):
            continue
        # 去掉行内注释
        line = line.split("#", 1)[0].strip()
        match = SPEC_RE.match(line)
        if not match:
            continue
        name = match.group("name").lower().replace("_", "-")
        spec = (match.group("spec") or "").strip()
        version = None
        if spec.startswith("=="):
            version = spec[2:].strip()
        packages.append({"name": name, "spec": spec or "*", "version": version})
    # 去重（同名保留首个）
    seen, unique = set(), []
    for pkg in packages:
        if pkg["name"] not in seen:
            seen.add(pkg["name"])
            unique.append(pkg)
    return unique


def build_sbom(packages, root_name="minirange"):
    """SPDX-lite：根组件 + 直接依赖边（树形结构，间接依赖标 unknown）。"""
    return {
        "sbomVersion": "0.1-skeleton",
        "root": root_name,
        "generatedBy": "sbom/scan.py",
        "packages": [
            {
                "name": pkg["name"],
                "version": pkg["version"],
                "versionSpec": pkg["spec"],
                "purl": f"pkg:pypi/{pkg['name']}@{pkg['version'] or pkg['spec']}",
                "depth": 1,
                "via": root_name,
            }
            for pkg in packages
        ],
        "edges": [{"from": root_name, "to": pkg["name"]} for pkg in packages],
        "note": "依赖树仅展开直接依赖；间接依赖（transitive）由后续版本补全。",
    }


def write_outputs(sbom, outdir):
    outdir = pathlib.Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    json_path = outdir / "sbom.json"
    csv_path = outdir / "sbom.csv"
    json_path.write_text(json.dumps(sbom, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "version", "versionSpec", "purl", "depth", "via"])
        for pkg in sbom["packages"]:
            writer.writerow(
                [pkg["name"], pkg["version"] or "", pkg["versionSpec"], pkg["purl"], pkg["depth"], pkg["via"]]
            )
    return json_path, csv_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange SBOM 依赖树解析")
    parser.add_argument("--requirements", default=str(DEFAULT_REQUIREMENTS))
    parser.add_argument("--out-dir", default=str(ROOT / "out"))
    parser.add_argument("--root-name", default="minirange")
    args = parser.parse_args(argv)

    path = pathlib.Path(args.requirements)
    if not path.exists():
        raise SystemExit(f"[error] 找不到依赖文件：{path}")
    packages = parse_requirements(path.read_text(encoding="utf-8"))
    if not packages:
        raise SystemExit(f"[error] 未解析到依赖：{path}")
    sbom = build_sbom(packages, args.root_name)
    json_path, csv_path = write_outputs(sbom, args.out_dir)
    print(f"[ok] {len(packages)} packages -> {json_path}")
    print(f"[ok] {csv_path}")
    print("[hint] python sbom/cve.py --from-sbom %s 生成 CVE 标注" % json_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
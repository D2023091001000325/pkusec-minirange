#!/usr/bin/env python3
# sim/launch.py
"""MiniRange 仿真骨架：按 topology.yaml 起容器节点、导出日志。

用法：
  python sim/launch.py --dry-run     # 只校验拓扑并打印计划（无需 Docker）
  python sim/launch.py               # 真起容器；按回车停止并导出 sim/logs/*.log
  python sim/launch.py --topology sim/topology.yaml --no-clean

验收：三条命令内起 3 个 alpine 容器同网桥、回车后 sim/logs/*.log 有东西。
"""
import argparse
import pathlib
import sys
import time

import yaml

try:  # docker SDK 是可选的：--dry-run 模式不依赖本机 Docker
    import docker
except ImportError:  # pragma: no cover - 环境相关
    docker = None

ROOT = pathlib.Path(__file__).resolve().parent
DEFAULT_TOPOLOGY = ROOT / "topology.yaml"

VALID_ROLES = {"target", "attacker", "detector"}


def load_topology(path=DEFAULT_TOPOLOGY):
    """读取并做最小校验，返回 dict。"""
    with open(path, encoding="utf-8") as f:
        topo = yaml.safe_load(f)
    if not isinstance(topo, dict):
        raise ValueError("topology 必须是 YAML 映射")
    for key in ("name", "network", "nodes"):
        if key not in topo:
            raise ValueError(f"topology 缺少字段: {key}")
    if not topo["nodes"]:
        raise ValueError("topology.nodes 不能为空")
    for node in topo["nodes"]:
        for key in ("name", "role", "image"):
            if key not in node:
                raise ValueError(f"节点缺少字段 {key}: {node}")
        if node["role"] not in VALID_ROLES:
            raise ValueError(f"未知 role: {node['role']}（允许 {sorted(VALID_ROLES)}）")
    return topo


def plan(topo):
    """把计划落成可读清单（--dry-run 输出，也是盲组时的展示素材）。"""
    lines = [
        f"[plan] topology: {topo['name']}",
        f"[plan] network : {topo['network']} (driver=bridge)",
    ]
    for node in topo["nodes"]:
        lines.append(
            f"[plan] node    : {node['name']} role={node['role']} image={node['image']}"
        )
    for edge in topo.get("edges", []):
        lines.append(f"[plan] edge    : {edge[0]} <-> {edge[1]}")
    traffic = topo.get("traffic", {})
    if traffic:
        lines.append(
            f"[plan] traffic : {traffic.get('pcap')} replay_on={traffic.get('replay_on')} "
            f"tool={traffic.get('tool')}"
        )
    return lines


def _require_docker():
    if docker is None:
        raise SystemExit(
            "[error] 未安装 docker SDK：pip install docker；或先用 --dry-run 校验拓扑"
        )


def ensure_network(name):
    client = docker.from_env()
    try:
        client.networks.get(name)
        print(f"[net] exists: {name}")
    except docker.errors.NotFound:
        client.networks.create(name, driver="bridge")
        print(f"[net] created: {name}")
    return client


def clean_nodes(client, prefix="minirange-"):
    for container in client.containers.list(all=True):
        if container.name.startswith(prefix):
            container.remove(force=True)
            print(f"[clean] removed {container.name}")


def launch(topo, client=None):
    client = client or docker.from_env()
    net = topo["network"]
    clean_nodes(client)
    ensure_network(net)
    handles = {}
    for node in topo["nodes"]:
        name = f"minirange-{node['name']}"
        container = client.containers.run(
            node["image"],
            command=node.get("cmd"),
            name=name,
            hostname=node["name"],
            network=net,
            detach=True,
            tty=True,
        )
        handles[node["name"]] = container
        print(f"[up] {node['name']} -> {container.short_id}")
        time.sleep(1)
    return handles


def dump_logs(handles, outdir=ROOT / "logs"):
    outdir.mkdir(exist_ok=True)
    for name, container in handles.items():
        (outdir / f"{name}.log").write_bytes(container.logs())
    print(f"[log] wrote {len(handles)} files to {outdir}")


def teardown(handles):
    for container in handles.values():
        container.remove(force=True)
    print("[done]")


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange 仿真骨架")
    parser.add_argument("--topology", default=str(DEFAULT_TOPOLOGY))
    parser.add_argument("--dry-run", action="store_true", help="只校验拓扑并打印计划")
    parser.add_argument("--wait", action="store_true", help="等待回车再导出日志（默认是）")
    parser.add_argument("--no-clean", action="store_true", help="结束后保留容器")
    args = parser.parse_args(argv)

    topo = load_topology(args.topology)
    print("\n".join(plan(topo)))

    if args.dry_run:
        print("[ok] dry-run 完成：拓扑校验通过（未连接 Docker）")
        return 0

    _require_docker()
    handles = launch(topo)
    try:
        input("按回车停止并导出日志...")
    finally:
        dump_logs(handles)
        if not args.no_clean:
            teardown(handles)
        else:
            print("[keep] 容器保留，可 docker ps 查看")
    return 0


if __name__ == "__main__":
    sys.exit(main())
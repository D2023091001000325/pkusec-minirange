#!/usr/bin/env python3
# sim/traffic.py
"""流量回放壳子：骨架阶段只打印将要执行的命令，留 --exec 接口。

用法：
  python sim/traffic.py --dry-run    # 打印回放命令（默认行为）
  python sim/traffic.py --exec       # 真跑：容器内装 tcpreplay 并回放

说明：1.10 前能「起节点 + 留回放口」就算过，不卡在 tcpreplay 安装上。
"""
import argparse
import pathlib

import yaml

try:
    import docker
except ImportError:  # pragma: no cover
    docker = None

ROOT = pathlib.Path(__file__).resolve().parent
DEFAULT_TOPO = ROOT / "topology.yaml"


def load_traffic(topology_path=DEFAULT_TOPO):
    with open(topology_path, encoding="utf-8") as f:
        topo = yaml.safe_load(f)
    return topo.get("traffic", {})


def replay(topology_path=DEFAULT_TOPO, execute=False):
    traffic = load_traffic(topology_path)
    node = traffic.get("replay_on")
    pcap = traffic.get("pcap")
    if not node or not pcap:
        print("[skip] no traffic config")
        return
    name = f"minirange-{node}"
    pcap_path = (ROOT.parent / pcap).as_posix()
    cmd = f"tcpreplay -i eth0 {pcap_path}"
    print(f"[replay] would run in {name}: {cmd}")

    if not execute:
        print("[hint] 加 --exec 真跑（要求容器已在运行，且容器内可安装 tcpreplay）")
        return

    if docker is None:
        raise SystemExit("[error] 未安装 docker SDK：pip install docker")

    container = docker.from_env().containers.get(name)
    print("[replay] installing tcpreplay ...")
    container.exec_run(["sh", "-c", "apk add --no-cache tcpreplay tcpdump"])
    print("[replay] posting packets ...")
    container.exec_run(["sh", "-c", cmd])
    print("[replay] done")


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange 流量回放壳子")
    parser.add_argument("--topology", default=str(DEFAULT_TOPO))
    parser.add_argument("--exec", action="store_true", help="真正执行回放")
    args = parser.parse_args(argv)
    replay(args.topology, execute=args.exec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
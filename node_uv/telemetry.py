#!/usr/bin/env python3
# node_uv/telemetry.py
"""假无人节点：向靶场网络发送 UDP JSON 遥测（方向⑫ 最小件）。

用法：
  python node_uv/telemetry.py --count 10 --interval 2
  python node_uv/telemetry.py --host 172.18.0.3 --port 9999 --count 5
"""
import argparse
import json
import math
import socket
import time


def build_packet(node_id, seq):
    return {
        "ts": int(time.time()),
        "node_id": node_id,
        "seq": seq,
        "lat": round(29.5600 + 0.0001 * seq, 5),
        "lon": round(106.5500 + 0.0001 * math.sin(seq / 3), 5),
        "alt": round(120 + 5 * math.sin(seq / 5), 1),
        "battery": max(5, 100 - seq * 0.2),
        "heading": round((seq * 15) % 360, 1),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange 假无人节点遥测")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--node-id", default="uav-1")
    parser.add_argument("--print-only", action="store_true", help="只打印不发送")
    args = parser.parse_args(argv)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for seq in range(args.count):
        packet = build_packet(args.node_id, seq)
        payload = json.dumps(packet, ensure_ascii=False).encode("utf-8")
        if args.print_only:
            print(f"[print] {args.host}:{args.port} <- {payload.decode('utf-8')}")
        else:
            try:
                sock.sendto(payload, (args.host, args.port))
                print(f"[sent] {args.node_id} seq={seq} -> {args.host}:{args.port}")
            except OSError as exc:
                print(f"[warn] 发送失败（目标未监听也可先打印留证）：{exc}")
                print(f"[print] {payload.decode('utf-8')}")
        if seq < args.count - 1:
            time.sleep(args.interval)
    sock.close()
    print(f"[done] {args.count} packets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
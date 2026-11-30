#!/usr/bin/env python3
# pcaps/make_demo_pcap.py
"""生成 10 包合成 pcap（方向④演示用，可复算）。

特点：Ethernet + IPv4 + TCP SYN 包，源 10.0.0.10 → 目标 10.0.0.20:1000-1009；
不针对任何真实主机，仅用于 tcpreplay 回放演示。

用法：python pcaps/make_demo_pcap.py   # 输出 pcaps/demo.pcap
"""
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "demo.pcap"


def ipv4_checksum(header):
    total = 0
    for i in range(0, len(header), 2):
        word = (header[i] << 8) + header[i + 1]
        total += word
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def build_packet(dport, seq):
    payload = b"MINIRANGE-DEMO"
    eth_dst = bytes.fromhex("020000000002")
    eth_src = bytes.fromhex("020000000001")
    eth_type = b"\x08\x00"
    ethernet = eth_dst + eth_src + eth_type

    src_ip = bytes([10, 0, 0, 10])
    dst_ip = bytes([10, 0, 0, 20])
    total_len = 20 + 20 + len(payload)
    ip_header_no_checksum = struct.pack(
        "!BBHHHBBH4s4s",
        0x45, 0, total_len, seq, 0x4000, 64, 6, 0, src_ip, dst_ip,
    )
    checksum = ipv4_checksum(ip_header_no_checksum)
    ip_header = struct.pack(
        "!BBHHHBBH4s4s",
        0x45, 0, total_len, seq, 0x4000, 64, 6, checksum, src_ip, dst_ip,
    )

    tcp = struct.pack(
        "!HHIIBBHHH",
        40000, dport, seq, 0, 0x50, 0x02, 8192, 0, 0,
    )
    return ethernet + ip_header + tcp + payload


def main():
    global_header = struct.pack(
        "<IHHiIII",
        0xA1B2C3D4, 2, 4, 0, 0, 65535, 1,
    )
    chunks = [global_header]
    base_ts = 1764400000
    for i in range(10):
        packet = build_packet(1000 + i, seq=1000 + i)
        record = struct.pack("<IIII", base_ts + i, i * 1000, len(packet), len(packet))
        chunks.append(record + packet)
    OUT.write_bytes(b"".join(chunks))
    print(f"[ok] wrote 10 packets -> {OUT}")


if __name__ == "__main__":
    main()
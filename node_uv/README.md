# node_uv/ 无人节点（方向⑫，可选）

最小目标：**能接一个假无人节点发遥测**——一条 UDP JSON 即算接入成功。

## 接入约定

- 传输：UDP，默认 `127.0.0.1:9999`（现场可改成 `detector-1` 容器地址）
- 报文：单行 JSON
  ```json
  {"ts": 1764xxx, "node_id": "uav-1", "lat": 29.56, "lon": 106.55, "alt": 120.5, "battery": 96.0, "heading": 45.0}
  ```
- 频率：默认 2 秒一条，`--count` 控制条数

## 用法

```bash
python node_uv/telemetry.py --count 10 --interval 2        # 默认发到 127.0.0.1:9999
python node_uv/telemetry.py --host 172.18.0.3 --port 9999   # 发到靶场网络的检测机
```

## 和靶场的衔接

1. `python sim/launch.py` 起三节点（同一 bridge 网络）；
2. `docker inspect minirange-detector-1` 拿到容器 IP；
3. `python node_uv/telemetry.py --host <detector-ip>` 发遥测；
4. 检测机侧用 `nc -ul 9999` 或自写接收器验证收到报文。

### ⚠️ 实测环境注意事项（2026-11-30，Docker Desktop 29.9.3 / WSL2）

- **宿主机直发容器桥 IP 不通**：Windows 宿主机 ping 容器桥接 IP（如 172.18.0.x）100% 丢包——Docker Desktop/WSL2 默认不让宿主机直连容器网段，`--host <detector-ip>` 在此环境收不到；
- **已验证可行的路径**：① 容器侧发包（`docker exec minirange-attacker-1 sh -c "echo ... | nc -u <detector-ip> 9999"` 实测送达）；② 或给检测机容器发布端口（`docker run -p 9999:9999/udp ...`）后宿主机发 `127.0.0.1:9999`；
- 真机 Linux 宿主环境无此限制，现场部署时按实际环境选择路径。

## 局限

- 无 ROS2 协议栈，仅 UDP 遥测原型；
- 无双向控制链路（只上行）；
- 接入靶场网络后的攻击/检测联动是扩展点（盲组拉懂 ROS 队友的方向）。

> AI生成

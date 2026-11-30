#!/usr/bin/env python3
# tests/test_topology.py
"""拓扑结构与仿真脚本可导入性测试（不依赖 Docker）。"""
import pathlib
import sys
import unittest

import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "sim"))


class TestTopology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.topo = yaml.safe_load((REPO / "sim" / "topology.yaml").read_text(encoding="utf-8"))

    def test_top_level_fields(self):
        for key in ("name", "network", "nodes", "edges", "traffic"):
            self.assertIn(key, self.topo)

    def test_three_roles(self):
        roles = {node["role"] for node in self.topo["nodes"]}
        self.assertEqual(roles, {"target", "attacker", "detector"})

    def test_nodes_have_required_fields(self):
        for node in self.topo["nodes"]:
            for key in ("name", "role", "image", "cmd"):
                self.assertIn(key, node)

    def test_traffic_config(self):
        traffic = self.topo["traffic"]
        self.assertEqual(traffic["replay_on"], "attacker-1")
        self.assertTrue(traffic["pcap"].endswith(".pcap"))

    def test_launch_import_and_validate(self):
        import launch  # noqa: E402 - sim/launch.py

        topo = launch.load_topology(REPO / "sim" / "topology.yaml")
        self.assertEqual(topo["network"], "minirange-net")
        plan_lines = launch.plan(topo)
        self.assertTrue(any("attacker-1" in line for line in plan_lines))

    def test_launch_rejects_bad_role(self):
        import launch  # noqa: E402

        topo = launch.load_topology(REPO / "sim" / "topology.yaml")
        topo["nodes"][0]["role"] = "not-a-role"
        import tempfile

        import yaml as _yaml

        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            _yaml.safe_dump(topo, f, allow_unicode=True)
            path = f.name
        with self.assertRaises(ValueError):
            launch.load_topology(path)


if __name__ == "__main__":
    unittest.main()
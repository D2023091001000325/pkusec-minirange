#!/usr/bin/env python3
# tests/test_sbom.py
"""供应链清点测试：解析、SBOM 结构、CVE 区间匹配、端到端检出。"""
import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "sbom"))


class TestSbom(unittest.TestCase):
    def test_parse_requirements(self):
        import scan  # noqa: E402 - sbom/scan.py

        text = """
# comment
docker>=7.0
pyyaml==6.0
requests[security]==2.31.0
-e .
"""
        pkgs = scan.parse_requirements(text)
        names = [p["name"] for p in pkgs]
        self.assertEqual(names, ["docker", "pyyaml", "requests"])
        self.assertEqual(pkgs[1]["version"], "6.0")
        self.assertEqual(pkgs[2]["version"], "2.31.0")

    def test_build_sbom_structure(self):
        import scan  # noqa: E402

        pkgs = [{"name": "pyyaml", "spec": ">=6.0", "version": None}]
        sbom = scan.build_sbom(pkgs)
        self.assertEqual(sbom["root"], "minirange")
        self.assertEqual(len(sbom["packages"]), 1)
        self.assertEqual(sbom["packages"][0]["depth"], 1)
        self.assertTrue(sbom["edges"])

    def test_version_range(self):
        import cve  # noqa: E402 - sbom/cve.py

        self.assertTrue(cve.version_in_range("5.0", ">=0,<5.1"))
        self.assertFalse(cve.version_in_range("5.1", ">=0,<5.1"))
        self.assertTrue(cve.version_in_range("2.28.0", ">=2.3.0,<2.31.0"))
        self.assertFalse(cve.version_in_range("2.31.0", ">=2.3.0,<2.31.0"))
        self.assertFalse(cve.version_in_range(None, ">=0,<5.1"))

    def test_end_to_end_detection(self):
        import cve  # noqa: E402
        import scan  # noqa: E402

        sample = REPO / "sbom" / "sample" / "requirements-vuln.txt"
        packages = scan.parse_requirements(sample.read_text(encoding="utf-8"))
        sbom = scan.build_sbom(packages)
        annotated, rows = cve.annotate(sbom, cve.load_db(REPO / "sbom" / "cve_db.json"))
        flagged = {row["package"] for row in rows}
        self.assertIn("pyyaml", flagged)
        self.assertIn("requests", flagged)
        self.assertIn("urllib3", flagged)
        self.assertIn("jinja2", flagged)
        self.assertIn("paramiko", flagged)
        self.assertNotIn("packaging", flagged)  # 23.2 无已知命中
        self.assertEqual(annotated["cveCount"], len(rows))

    def test_clean_requirements_no_hits(self):
        import cve  # noqa: E402
        import scan  # noqa: E402

        packages = scan.parse_requirements((REPO / "requirements.txt").read_text(encoding="utf-8"))
        sbom = scan.build_sbom(packages)
        _, rows = cve.annotate(sbom, cve.load_db(REPO / "sbom" / "cve_db.json"))
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
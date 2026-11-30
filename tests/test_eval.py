#!/usr/bin/env python3
# tests/test_eval.py
"""评测链路测试：判分、P95、令牌桶、mock 全流程（离线）。"""
import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "eval"))


class TestEval(unittest.TestCase):
    def test_score_item_all_keywords(self):
        import run  # noqa: E402 - eval/run.py

        item = {"keywords": ["无认证", "明文"]}
        ok, cov = run.score_item(item, "Modbus 无认证、明文传输")
        self.assertTrue(ok)
        self.assertEqual(cov, 1.0)
        ok2, cov2 = run.score_item(item, "Modbus 无认证")
        self.assertFalse(ok2)
        self.assertEqual(cov2, 0.5)

    def test_score_item_empty_output(self):
        import run  # noqa: E402

        item = {"keywords": ["暴力破解"]}
        ok, cov = run.score_item(item, "")
        self.assertFalse(ok)
        self.assertEqual(cov, 0.0)

    def test_p95(self):
        import run  # noqa: E402

        self.assertEqual(run.p95([]), 0.0)
        self.assertEqual(run.p95([10.0]), 10.0)
        # 100 个数：1..100，P95 应取第 95 个
        self.assertEqual(run.p95(list(range(1, 101))), 95.0)

    def test_token_bucket_limits(self):
        import time

        import run  # noqa: E402

        bucket = run.TokenBucket(rate=50.0, capacity=2)
        start = time.monotonic()
        for _ in range(5):
            self.assertTrue(bucket.acquire())
        elapsed = time.monotonic() - start
        # 容量 2 + 需要 3 个令牌，rate=50/s → 至少 ~0.06s
        self.assertGreater(elapsed, 0.03)

    def test_mock_pipeline_summary(self):
        import run  # noqa: E402

        items = run.load_dataset(REPO / "eval" / "dataset" / "sec_eval.jsonl", limit=10)
        self.assertEqual(len(items), 10)
        bucket = run.TokenBucket(rate=1000.0, capacity=100)
        results = run.run_model("mock-a", "mock", items, bucket, workers=4)
        summary = run.summarize(results)
        self.assertEqual(summary["n"], 10)
        self.assertEqual(summary["errors"], 0)
        self.assertGreaterEqual(summary["accuracy"], 0.0)
        self.assertLessEqual(summary["accuracy"], 1.0)
        self.assertGreater(summary["p95_ms"], 0)

    def test_dataset_integrity(self):
        import json

        path = REPO / "eval" / "dataset" / "sec_eval.jsonl"
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 50)
        types = set()
        for line in lines:
            item = json.loads(line)
            types.add(item["type"])
            self.assertTrue(item["id"])
            self.assertTrue(item["prompt"])
            self.assertTrue(item["reference"])
            self.assertGreater(len(item["keywords"]), 0)
        self.assertEqual(types, {"sec_qa", "alert_attr"})


if __name__ == "__main__":
    unittest.main()
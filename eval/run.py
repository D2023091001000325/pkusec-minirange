#!/usr/bin/env python3
# eval/run.py
"""大模型安全评测骨架：批量跑 + 确定性判分。

两种 provider：
  --provider mock   离线确定性模拟（零网络依赖，可复算，演示口径用）
  --provider openai 任意 OpenAI 兼容 /chat/completions 端点
                     （--base-url / --api-key，或环境变量 OPENAI_BASE_URL / OPENAI_API_KEY）

限流与重试：
  令牌桶（TokenBucket）控制请求速率 + 指数退避重试，避免 429/超时打挂。

用法：
  python eval/run.py --provider mock --models mock-a,mock-b
  python eval/run.py --provider openai --models gpt-4o-mini --base-url http://127.0.0.1:8000/v1

产物：eval/results/run-<ts>.jsonl 与 latest.jsonl
"""
import argparse
import hashlib
import json
import math
import pathlib
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import httpx
except ImportError:  # pragma: no cover - 环境相关
    httpx = None

ROOT = pathlib.Path(__file__).resolve().parent
DATASET = ROOT / "dataset" / "sec_eval.jsonl"
RESULTS = ROOT / "results"

SYSTEM_PROMPT = (
    "你是工控网络安全分析助手。回答简洁、直接、可核验；"
    "告警归因题先给攻击类型标签，再给一句依据。"
)


# ---------------------------------------------------------------- 数据集与判分
def load_dataset(path=DATASET, limit=None):
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items[: limit] if limit else items


def score_item(item, output):
    """确定性判分：关键词覆盖率。返回 (correct, coverage)。

    规则：所有 keywords 都在输出中出现（大小写不敏感）才判正确。
    """
    text = (output or "").lower()
    keywords = [k.lower() for k in item.get("keywords", [])]
    if not keywords:
        return False, 0.0
    hits = sum(1 for k in keywords if k in text)
    coverage = hits / len(keywords)
    return coverage == 1.0, coverage


def p95(latencies):
    """P95 时延（毫秒）。空列表返回 0。"""
    if not latencies:
        return 0.0
    ordered = sorted(latencies)
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return float(ordered[index])


# ---------------------------------------------------------------- 令牌桶
class TokenBucket:
    """经典令牌桶：rate 个/秒，capacity 桶容量。线程安全。"""

    def __init__(self, rate=2.0, capacity=None):
        self.rate = float(rate)
        self.capacity = float(capacity if capacity is not None else max(1.0, rate))
        self.tokens = self.capacity
        self.timestamp = time.monotonic()
        self.lock = threading.Lock()

    def acquire(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            with self.lock:
                now = time.monotonic()
                elapsed = now - self.timestamp
                self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
                self.timestamp = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return True
                need = (1.0 - self.tokens) / self.rate
            if deadline is not None and time.monotonic() + need > deadline:
                return False
            time.sleep(need)


# ---------------------------------------------------------------- mock provider
MOCK_ACCURACY = {"mock-a": 0.85, "mock-b": 0.62}


def mock_answer(item, model):
    """确定性模拟：按 (id, model) 哈希决定是否答对，并给出确定性时延。"""
    seed = hashlib.md5(f"{item['id']}:{model}".encode()).hexdigest()
    value = int(seed[:8], 16) % 100
    latency_ms = 20 + (int(seed[8:12], 16) % 140)  # 20~160ms
    threshold = MOCK_ACCURACY.get(model, 0.7) * 100
    if value < threshold:
        # 答对：把 reference 收敛成简洁输出（包含全部关键词）
        answer = f"答案：{item['reference']}"
        return answer, latency_ms, None
    # 答错：只吐一个模糊结论（大概率不命中关键词）
    answer = "答案：无法确定，建议人工复核该告警。"
    return answer, latency_ms, None


# ---------------------------------------------------------------- openai provider
def call_openai(item, model, base_url, api_key, timeout=30.0, max_retries=3):
    """OpenAI 兼容 chat/completions 调用，指数退避重试。返回 (output, latency_ms, error)。"""
    if httpx is None:
        return "", 0, "httpx 未安装"
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": item["prompt"]},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    last_error = None
    for attempt in range(max_retries):
        started = time.monotonic()
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=timeout)
            latency_ms = (time.monotonic() - started) * 1000
            if resp.status_code >= 500 or resp.status_code == 429:
                raise httpx.HTTPStatusError(f"status {resp.status_code}", request=resp.request, response=resp)
            resp.raise_for_status()
            data = resp.json()
            output = data["choices"][0]["message"]["content"]
            return output, latency_ms, None
        except Exception as exc:  # noqa: BLE001 - 统一转成 error 字符串
            last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(0.5 * (2 ** attempt))
    return "", 0.0, last_error


# ---------------------------------------------------------------- 执行
def run_model(model, provider, items, bucket, workers=4, base_url="", api_key="", timeout=30.0):
    """并发跑单个模型，返回逐条结果列表。"""

    def work(item):
        bucket.acquire()
        if provider == "mock":
            output, latency_ms, error = mock_answer(item, model)
        else:
            output, latency_ms, error = call_openai(item, model, base_url, api_key, timeout=timeout)
        correct, coverage = (False, 0.0)
        if error is None:
            correct, coverage = score_item(item, output)
        return {
            "id": item["id"],
            "type": item["type"],
            "model": model,
            "provider": provider,
            "correct": correct,
            "coverage": round(coverage, 4),
            "latency_ms": round(latency_ms, 1),
            "output": output,
            "error": error,
            "ts": int(time.time()),
        }

    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(work, item): item for item in items}
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda r: r["id"])
    return results


def summarize(results):
    """单模型汇总：样本数、错误数、准确率、P95、幻觉代理率（零覆盖率占比）。"""
    n = len(results)
    errors = sum(1 for r in results if r["error"])
    valid = [r for r in results if not r["error"]]
    correct = sum(1 for r in valid if r["correct"])
    latencies = [r["latency_ms"] for r in valid]
    zero_cov = sum(1 for r in valid if r["coverage"] == 0.0)
    return {
        "n": n,
        "errors": errors,
        "accuracy": round(correct / len(valid), 4) if valid else 0.0,
        "p95_ms": round(p95(latencies), 1) if latencies else 0.0,
        "hallucination_proxy": round(zero_cov / len(valid), 4) if valid else 0.0,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniRange 大模型安全评测")
    parser.add_argument("--provider", choices=["mock", "openai"], default="mock")
    parser.add_argument("--models", default="mock-a,mock-b", help="逗号分隔")
    parser.add_argument("--dataset", default=str(DATASET))
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--rate", type=float, default=2.0, help="令牌桶速率（个/秒）")
    parser.add_argument("--capacity", type=float, default=None)
    parser.add_argument("--base-url", default="")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--out-dir", default=str(RESULTS))
    args = parser.parse_args(argv)

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    items = load_dataset(args.dataset, args.limit)
    bucket = TokenBucket(rate=args.rate, capacity=args.capacity)
    outdir = pathlib.Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    all_results = []
    for model in models:
        print(f"[run] model={model} provider={args.provider} items={len(items)}")
        results = run_model(
            model,
            args.provider,
            items,
            bucket,
            workers=args.workers,
            base_url=args.base_url,
            api_key=args.api_key,
            timeout=args.timeout,
        )
        all_results.extend(results)
        print(f"[done] {model}: {summarize(results)}")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    run_path = outdir / f"run-{stamp}.jsonl"
    latest_path = outdir / "latest.jsonl"
    for path in (run_path, latest_path):
        with open(path, "w", encoding="utf-8") as f:
            for row in all_results:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[out] {run_path}")
    print(f"[out] {latest_path}")
    print("[hint] python eval/report.py 生成对比报告")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
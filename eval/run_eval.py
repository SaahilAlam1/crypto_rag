"""Retrieval evaluation: for each question, is the expected article in the top-k results?

Usage: python -m eval.run_eval [eval/questions.json] [k]
Reports hit@1, hit@k (Recall@k), MRR, and p50/p95 retrieval latency.
"""
import json
import statistics
import sys
import time

from rag.index import search


def main(path: str = "eval/questions.json", k: int = 5) -> None:
    items = json.load(open(path))
    hit1 = hitk = 0
    reciprocal = []
    latencies_ms = []
    misses = []
    for item in items:
        t0 = time.perf_counter()
        results = search(item["question"], top_k=k)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        urls = [r["url"] for r in results]
        expected = item["expected_url"]
        if expected in urls:
            rank = urls.index(expected) + 1
            hit1 += rank == 1
            hitk += 1
            reciprocal.append(1 / rank)
        else:
            reciprocal.append(0.0)
            misses.append(item["question"])

    n = len(items)
    lat_sorted = sorted(latencies_ms)
    p50 = statistics.median(lat_sorted)
    p95 = lat_sorted[max(0, int(0.95 * n) - 1)]

    print(f"Questions: {n}")
    print(f"hit@1:     {hit1 / n:.1%}")
    print(f"hit@{k}:     {hitk / n:.1%} ({hitk}/{n})")
    print(f"MRR:       {sum(reciprocal) / n:.3f}")
    print(f"p50 (ms):  {p50:.2f}")
    print(f"p95 (ms):  {p95:.2f}")
    if misses:
        print("\nMisses:")
        for q in misses:
            print(f"- {q}")


if __name__ == "__main__":
    main(
        sys.argv[1] if len(sys.argv) > 1 else "eval/questions.json",
        int(sys.argv[2]) if len(sys.argv) > 2 else 5,
    )

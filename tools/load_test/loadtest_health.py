"""
Lightweight, honest concurrent-request check against a live server —
NOT a claim of "load testing at production scale." Reports real numbers
from real requests, nothing extrapolated or simulated.
"""
import asyncio
import time
import httpx

API = "http://127.0.0.1:8000"

async def worker(client, n, results):
    for _ in range(n):
        t0 = time.perf_counter()
        r = await client.get(f"{API}/health")
        dt = time.perf_counter() - t0
        results.append((r.status_code, dt))

async def main():
    async with httpx.AsyncClient() as client:
        # Warm up
        await client.get(f"{API}/health")

        for concurrency in [1, 10, 50]:
            results = []
            t0 = time.perf_counter()
            await asyncio.gather(*[worker(client, 20, results) for _ in range(concurrency)])
            total_time = time.perf_counter() - t0
            total_requests = len(results)
            statuses = set(r[0] for r in results)
            latencies = sorted(r[1] for r in results)
            p50 = latencies[len(latencies)//2] * 1000
            p95 = latencies[int(len(latencies)*0.95)] * 1000
            rps = total_requests / total_time
            print(f"concurrency={concurrency:3d}  requests={total_requests:4d}  "
                  f"time={total_time:.2f}s  rps={rps:.1f}  p50={p50:.1f}ms  p95={p95:.1f}ms  statuses={statuses}")

asyncio.run(main())

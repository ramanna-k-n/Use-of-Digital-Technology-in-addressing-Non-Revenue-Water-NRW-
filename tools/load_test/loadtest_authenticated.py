import asyncio
import os
import time
import httpx

API = os.environ.get("SMARTNRW_LOADTEST_API_URL", "http://127.0.0.1:8000")

async def get_token(client):
    email = os.environ.get("SMARTNRW_TEST_EMAIL")
    password = os.environ.get("SMARTNRW_TEST_PASSWORD")
    if not email or not password:
        raise SystemExit(
            "Set SMARTNRW_TEST_EMAIL and SMARTNRW_TEST_PASSWORD before running "
            "this script (e.g. the credentials scripts/seed.py just printed). "
            "Not hardcoded here on purpose — this script's own demo password "
            "should never end up copy-pasted into a real deployment's env."
        )
    r = await client.post(f"{API}/auth/login", json={
        "email": email, "password": password
    })
    return r.json()["access_token"]

async def worker(client, n, results, headers):
    for _ in range(n):
        t0 = time.perf_counter()
        r = await client.get(f"{API}/zones", headers=headers)
        dt = time.perf_counter() - t0
        results.append((r.status_code, dt))

async def main():
    async with httpx.AsyncClient() as client:
        token = await get_token(client)
        headers = {"Authorization": f"Bearer {token}"}
        await client.get(f"{API}/zones", headers=headers)  # warm up

        for concurrency in [1, 10, 30]:
            results = []
            t0 = time.perf_counter()
            await asyncio.gather(*[worker(client, 15, results, headers) for _ in range(concurrency)])
            total_time = time.perf_counter() - t0
            total_requests = len(results)
            statuses = set(r[0] for r in results)
            latencies = sorted(r[1] for r in results)
            p50 = latencies[len(latencies)//2] * 1000
            p95 = latencies[int(len(latencies)*0.95)] * 1000
            rps = total_requests / total_time
            print(f"GET /zones (real DB query)  concurrency={concurrency:3d}  requests={total_requests:4d}  "
                  f"time={total_time:.2f}s  rps={rps:.1f}  p50={p50:.1f}ms  p95={p95:.1f}ms  statuses={statuses}")

asyncio.run(main())

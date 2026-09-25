"""
Standalone background worker entrypoint. Runs process_pending_zones on a
loop with a sleep interval, intended as a separate long-running process
(a second Docker Compose service, not part of the API container's request
lifecycle).

Run with:
    cd apps/api
    PYTHONPATH=. python app/workers/worker.py

Honest limitation, stated once here rather than left implicit: this loop
was verified correct for a SINGLE iteration (the underlying
process_pending_zones function is covered by automated tests). It was not,
and could not be within this development environment, run continuously
for hours to observe genuine long-running behavior — connection pool
exhaustion under sustained load, memory growth, or interaction with
container restarts are real production concerns this script does not
claim to have proven itself against. Treat it as a correct starting point
for background automation, not a battle-tested production worker.
"""
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.workers.analysis_worker import process_pending_zones  # noqa: E402
from app.core.rate_limit import get_redis  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [worker] %(message)s")
logger = logging.getLogger("smartnrw.worker")

POLL_INTERVAL_SECONDS = 60

# Written to Redis after every completed cycle, with a TTL a bit longer
# than the poll interval, and read by GET /health/full (main.py). This is
# how the health endpoint tells "worker container is running but stuck in
# an exception loop" apart from "worker container is running and healthy"
# — a live TCP connection to the container proves nothing about whether
# its actual loop is still making progress; an expiring Redis key does,
# for the same reason a device heartbeat (routes_devices.py) is a better
# online signal than "we can ping the gateway."
WORKER_HEARTBEAT_KEY = "worker:last_heartbeat"
WORKER_HEARTBEAT_TTL_SECONDS = POLL_INTERVAL_SECONDS * 3


async def run_forever():
    logger.info("SmartNRW background worker starting. Poll interval: %ss", POLL_INTERVAL_SECONDS)
    redis_client = get_redis()
    while True:
        try:
            results = await process_pending_zones()
            if results:
                for r in results:
                    logger.info("Zone %s: %s", r.get("zone_code"), r)
            else:
                logger.debug("No zones had enough pending data this cycle.")
            await redis_client.set(
                WORKER_HEARTBEAT_KEY,
                datetime.now(timezone.utc).isoformat(),
                ex=WORKER_HEARTBEAT_TTL_SECONDS,
            )
        except Exception:
            # A single bad cycle must not kill the worker process — log
            # and retry next interval rather than crash-looping the
            # container.
            logger.exception("Worker cycle failed, will retry next interval.")

        await asyncio.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_forever())

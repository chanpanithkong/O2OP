"""Standalone Redis-coordinated background sweep worker (app.worker)."""
import asyncio
import logging
from app.core.config import get_settings
from app.services import paying

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("app.worker")


async def _acquire_lock(redis_client, key: str, ttl: int = 10) -> bool:
    if redis_client is None:
        return True
    try:
        return bool(await redis_client.set(key, "1", ex=ttl, nx=True))
    except Exception as exc:
        logger.warning("Redis lock unavailable (%s); falling back to in-process execution", exc)
        return True


async def run_worker() -> None:
    s = get_settings()
    redis_client = None
    if s.REDIS_URL:
        try:
            import redis.asyncio as aioredis
            redis_client = aioredis.from_url(s.REDIS_URL, decode_responses=True)
            await redis_client.ping()
            logger.info("Connected to Redis for distributed worker lock coordination")
        except Exception as exc:
            logger.warning("Redis connection failed (%s); using in-process fallback", exc)
            redis_client = None

    interval = max(2, int(s.PAYMENT_WORKER_SECONDS))
    logger.info("Starting KampuShop background worker (interval=%ss)", interval)
    while True:
        try:
            if await _acquire_lock(redis_client, "kampushop:worker:payment_sweep", ttl=max(5, interval * 2)):
                await paying.run_once()
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Worker sweep pass failed")
        await asyncio.sleep(interval)

    if redis_client is not None:
        await redis_client.aclose()


if __name__ == "__main__":
    asyncio.run(run_worker())

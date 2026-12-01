from redis.asyncio import Redis
import json

from app.config import settings


redis = Redis.from_url(settings.redis_url, decode_responses=True)


async def get_cache(key: str):
    try:
        value = await redis.get(key)
        if value:
            return json.loads(value)
    except Exception:
        return None
    return None


async def set_cache(key: str, value, seconds: int = 60) -> None:
    try:
        await redis.set(key, json.dumps(value), ex=seconds)
    except Exception:
        pass


async def clear_task_cache() -> None:
    try:
        keys = []
        async for key in redis.scan_iter(match="tasks:*"):
            keys.append(key)

        if keys:
            await redis.delete(*keys)
    except Exception:
        pass

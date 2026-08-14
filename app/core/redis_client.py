import json
import redis
from app.core.config import settings

if settings.REDIS_URL:
    r = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
    )
else:
    r = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        decode_responses=True,
    )


def get_cache(key):
    data = r.get(key)
    return json.loads(data) if data else None


def set_cache(key, value):
    r.setex(key, 3600, json.dumps(value))

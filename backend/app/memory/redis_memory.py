import json

from redis.asyncio import Redis

from app.config.settings import settings


class ShortTermMemory:
    def __init__(self):
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)

    async def append(self, conversation_id: str, role: str, content: str) -> None:
        key = f"memory:{conversation_id}"
        await self.redis.rpush(key, json.dumps({"role": role, "content": content}))
        await self.redis.ltrim(key, -12, -1)
        await self.redis.expire(key, 60 * 60 * 24)

    async def recent(self, conversation_id: str) -> list[dict[str, str]]:
        values = await self.redis.lrange(f"memory:{conversation_id}", 0, -1)
        return [json.loads(value) for value in values]


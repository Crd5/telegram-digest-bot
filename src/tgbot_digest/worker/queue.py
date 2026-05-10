from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from redis.asyncio import Redis


@dataclass(frozen=True)
class QueuedJob:
    job_id: int
    kind: str
    payload: dict[str, Any]


class RedisJobQueue:
    def __init__(self, redis: Redis, queue_name: str) -> None:
        self.redis = redis
        self.queue_name = queue_name

    async def push(self, job: QueuedJob) -> None:
        await self.redis.lpush(self.queue_name, json.dumps(asdict(job)))

    async def pop(self, timeout: int = 5) -> QueuedJob | None:
        item = await self.redis.brpop(self.queue_name, timeout=timeout)
        if item is None:
            return None
        _, raw = item
        data = json.loads(raw)
        return QueuedJob(job_id=int(data["job_id"]), kind=data["kind"], payload=data["payload"])

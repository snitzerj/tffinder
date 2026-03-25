from __future__ import annotations

import asyncio
import random
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict
from urllib.parse import urlsplit

import aiohttp


@dataclass(slots=True)
class PoliteSettings:
    min_delay: float = 1.5
    jitter: float = 0.75
    max_concurrent_per_host: int = 2
    retries: int = 2
    backoff_factor: float = 1.8


class RequestLimiter:
    """Throttles outbound requests so we do not hammer retailer servers."""

    def __init__(self, settings: PoliteSettings | None = None):
        self.settings = settings or PoliteSettings()
        self._last_request: Dict[str, float] = defaultdict(lambda: 0.0)
        self._locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._semaphores: Dict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(self.settings.max_concurrent_per_host)
        )

    async def fetch(self, session: aiohttp.ClientSession, url: str, **kwargs) -> str:
        host = urlsplit(url).netloc or "default"
        semaphore = self._semaphores[host]
        async with semaphore:
            await self._respect_delay(host)
            attempt = 0
            while True:
                try:
                    async with session.get(url, **kwargs) as resp:
                        resp.raise_for_status()
                        return await resp.text()
                except Exception:
                    attempt += 1
                    if attempt > self.settings.retries:
                        raise
                    await asyncio.sleep(self._backoff_delay(attempt))

    async def _respect_delay(self, host: str) -> None:
        lock = self._locks[host]
        async with lock:
            now = time.monotonic()
            elapsed = now - self._last_request[host]
            min_wait = self.settings.min_delay + random.random() * self.settings.jitter
            if elapsed < min_wait:
                await asyncio.sleep(min_wait - elapsed)
            self._last_request[host] = time.monotonic()

    def _backoff_delay(self, attempt: int) -> float:
        return (self.settings.backoff_factor ** attempt) + random.random() * self.settings.jitter

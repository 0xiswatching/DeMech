
import asyncio
from typing import Optional

import aiohttp


class UplinkClient:
    """
    Thin HTTP client that connects the edge agent to the coordinator API.

    The client keeps a long lived aiohttp session and will retry on
    transient network errors. Call `run()` once in the background to
    keep the session alive and then use the helper methods from the task
    runner.
    """

    def __init__(self, url: str, signer) -> None:
        self.url = url.rstrip("/")
        self.signer = signer
        self.session: Optional[aiohttp.ClientSession] = None

    async def run(self) -> None:
        while True:
            try:
                async with aiohttp.ClientSession() as sess:
                    self.session = sess
                    # Keep the session open until cancelled.
                    while True:
                        await asyncio.sleep(1.0)
            except Exception:
                # Back off a little before trying again.
                self.session = None
                await asyncio.sleep(2.0)

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self.session is None:
            # In practice `run()` should already be active, but this
            # fallback keeps things predictable in tests.
            self.session = aiohttp.ClientSession()
        return self.session

    async def pull_task(self):
        sess = await self._ensure_session()
        pk = self.signer.pubkey()
        async with sess.get(f"{self.url}/api/tasks/next", params={"pk": pk}) as r:
            return await r.json()

    async def submit_root(self, task, root_hex: str, leaf_hashes: list[str]):
        sess = await self._ensure_session()
        payload = {
            "task": task["id"],
            "root": root_hex,
            "pk": self.signer.pubkey(),
            "leaf_hashes": leaf_hashes,
        }
        async with sess.post(f"{self.url}/api/tasks/report", json=payload) as r:
            return await r.json()

    async def get_proof(self, task_id: str, index: int):
        sess = await self._ensure_session()
        params = {"task": task_id, "index": index}
        async with sess.get(f"{self.url}/api/tasks/proof", params=params) as r:
            return await r.json()

    async def complete(self, task_id: str):
        sess = await self._ensure_session()
        async with sess.post(
            f"{self.url}/api/tasks/complete", json={"task": task_id}
        ) as r:
            return await r.json()

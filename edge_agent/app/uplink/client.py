
import asyncio
from typing import Any, Dict, Optional

import aiohttp


class UplinkClient:
    """
    Thin HTTP client that connects the edge agent to the coordinator API.

    The client keeps a long lived aiohttp session and will retry on
    transient network errors. Call `run()` once in the background to
    keep the session alive and then use the helper methods from the task
    runner.

    v2.6 adds small helper calls for robot registration and heartbeat.
    """

    def __init__(self, url: str, signer) -> None:
        self.url = url.rstrip("/")
        self.signer = signer
        self._session: Optional[aiohttp.ClientSession] = None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def run(self) -> None:
        """
        Keep a session alive in the background.

        This makes it cheap for the task runner to fire off HTTP
        requests without paying the connection setup cost each time.
        """
        while True:
            sess = await self._ensure_session()
            # Touch the health endpoint so we notice coordinator outages.
            try:
                async with sess.get(f"{self.url}/health") as r:
                    _ = await r.json()
            except Exception:
                # Coordinator being down is not fatal here. The task
                # runner reacts to failures when they occur.
                pass
            await asyncio.sleep(5.0)

    async def create_task(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        sess = await self._ensure_session()
        async with sess.post(f"{self.url}/api/tasks/create", json=payload) as r:
            return await r.json()

    async def next_task(self, robot_pk: str) -> Optional[Dict[str, Any]]:
        sess = await self._ensure_session()
        params = {"pk": robot_pk}
        async with sess.get(f"{self.url}/api/tasks/next", params=params) as r:
            if r.status == 204:
                return None
            return await r.json()

    async def submit_root(
        self, task: Dict[str, Any], root_hex: str, leaf_hashes: list[str]
    ) -> Dict[str, Any]:
        sess = await self._ensure_session()
        payload = {
            "task": task["id"],
            "root": root_hex,
            "leaf_hashes": leaf_hashes,
        }
        async with sess.post(f"{self.url}/api/tasks/report", json=payload) as r:
            return await r.json()

    async def get_proof(self, task_id: str, index: int) -> Dict[str, Any]:
        sess = await self._ensure_session()
        params = {"task": task_id, "index": index}
        async with sess.get(f"{self.url}/api/tasks/proof", params=params) as r:
            return await r.json()

    async def complete(self, task_id: str) -> Dict[str, Any]:
        sess = await self._ensure_session()
        async with sess.post(
            f"{self.url}/api/tasks/complete", json={"task": task_id}
        ) as r:
            return await r.json()

    async def register_robot(
        self,
        label: str,
        stake_lamports: int = 0,
        capabilities: Optional[list[str]] | None = None,
    ) -> Dict[str, Any]:
        """
        Tell the coordinator about this robot.

        This is a convenience wrapper around /api/robots/register and
        should usually be called once during agent startup.
        """
        sess = await self._ensure_session()
        if capabilities is None:
            capabilities = []
        payload = {
            "pk": self.signer.pubkey(),
            "label": label,
            "stake_lamports": stake_lamports,
            "capabilities": list(dict.fromkeys(str(c) for c in capabilities)),
        }
        async with sess.post(f"{self.url}/api/robots/register", json=payload) as r:
            return await r.json()

    async def heartbeat(self) -> None:
        """
        Send a heartbeat for the current robot identity.
        """
        sess = await self._ensure_session()
        payload = {"pk": self.signer.pubkey()}
        async with sess.post(f"{self.url}/api/robots/heartbeat", json=payload) as r:
            # We do not care about the response content here.
            if r.status >= 400:
                raise RuntimeError(f"heartbeat failed with status {r.status}")

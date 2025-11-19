import asyncio, aiohttp, hashlib

class UplinkClient:
    def __init__(self, url: str, signer):
        self.url = url
        self.signer = signer
        self.session = None

    async def run(self):
        async with aiohttp.ClientSession() as sess:
            self.session = sess
            while True:
                await asyncio.sleep(1)

    async def pull_task(self):
        async with self.session.get(self.url + "/api/tasks/next?pk=" + self.signer.pubkey()) as r:
            return await r.json()

    async def submit_root(self, task, root_hex: str, leaf_hashes: list[str]):
        payload = {"task": task["id"], "root": root_hex, "pk": self.signer.pubkey(), "leaf_hashes": leaf_hashes}
        async with self.session.post(self.url + "/api/tasks/report", json=payload) as r:
            return await r.json()

    async def get_proof(self, task_id: str, index: int):
        async with self.session.get(self.url + f"/api/tasks/proof?task={task_id}&index={index}") as r:
            return await r.json()

    async def complete(self, task_id: str):
        async with self.session.post(self.url + "/api/tasks/complete", json={"task": task_id}) as r:
            return await r.json()

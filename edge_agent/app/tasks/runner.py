import asyncio, hashlib

class TaskRunner:
    def __init__(self, uplink, telemetry, merkle, signer, cfg, ros):
        self.uplink = uplink
        self.telemetry = telemetry
        self.merkle = merkle
        self.signer = signer
        self.cfg = cfg
        self.ros = ros

    async def run_loop(self):
        while True:
            try:
                task = await self.uplink.pull_task()
                if not task or not task.get("id"):
                    await asyncio.sleep(1.0)
                    continue
                leaves = await self.telemetry.drain(n=16)
                # Build Merkle tree and prepare leaf hashes for coordinator
                root_hex, tree = self.merkle.build(leaves)
                leaf_hashes = [hashlib.sha256(l).hexdigest() for l in leaves]
                await self.uplink.submit_root(task, root_hex, leaf_hashes)

                # Optionally request a proof for leaf 0 to self-check
                _proof = await self.uplink.get_proof(task["id"], 0)

                await asyncio.sleep(0.3)
                await self.uplink.complete(task["id"])
            except Exception:
                await asyncio.sleep(1.0)

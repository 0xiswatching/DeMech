
import asyncio
import hashlib


class TaskRunner:
    """
    Glue layer between the uplink, telemetry system, Merkle builder and ROS2 bridge.

    The current implementation keeps the execution model intentionally
    simple: whenever a task is pulled it commands a small forward motion,
    collects a batch of telemetry frames, submits the Merkle root and
    completes the task.

    This is enough to exercise the full loop without constraining future
    task semantics.
    """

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

                # Very small "do something" hook: nudge forward a bit.
                try:
                    await self.ros.cmd_velocity(0.2, 0.0)
                except Exception:
                    # Running without ROS2 is allowed.
                    pass

                leaves = await self.telemetry.drain(n=16)
                root_hex, tree = self.merkle.build(leaves)
                leaf_hashes = [hashlib.sha256(l).hexdigest() for l in leaves]

                await self.uplink.submit_root(task, root_hex, leaf_hashes)
                _ = await self.uplink.get_proof(task["id"], 0)

                await asyncio.sleep(0.3)
                await self.uplink.complete(task["id"])
            except Exception:
                # On any failure back off a bit before retrying.
                await asyncio.sleep(1.0)

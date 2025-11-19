import asyncio
from ..wallet.signer import SolanaSigner
from ..uplink.client import UplinkClient
from ..telemetry.collector import TelemetryCollector
from ..telemetry.merkle import MerkleBuilder
from ..tasks.runner import TaskRunner
from ..ros2.bridge import Ros2Bridge

async def launch_one(url: str, seed: int):
    signer = SolanaSigner(secret=bytes([seed])*64)
    uplink = UplinkClient(url, signer)
    telemetry = TelemetryCollector(cfg=None)
    merkle = MerkleBuilder()
    ros = Ros2Bridge(enable=False)
    runner = TaskRunner(uplink, telemetry, merkle, signer, cfg=None, ros=ros)
    await asyncio.gather(uplink.run(), telemetry.run(), ros.run(), runner.run_loop())

async def launch_many(count: int, coordinator_url: str):
    await asyncio.gather(*[launch_one(coordinator_url, i+1) for i in range(count)])

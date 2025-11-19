import asyncio
from .tasks.runner import TaskRunner
from .wallet.signer import SolanaSigner
from .uplink.client import UplinkClient
from .telemetry.collector import TelemetryCollector
from .telemetry.merkle import MerkleBuilder
from .config.loader import AgentConfig
from .ros2.bridge import Ros2Bridge

async def main():
    cfg = AgentConfig.load()
    signer = SolanaSigner.from_file(cfg.keys.key_file)
    uplink = UplinkClient(cfg.uplink.url, signer=signer)
    telemetry = TelemetryCollector(cfg)
    merkle = MerkleBuilder()
    ros = Ros2Bridge(enable=cfg.ros2.enable)
    runner = TaskRunner(uplink=uplink, telemetry=telemetry, merkle=merkle, signer=signer, cfg=cfg, ros=ros)
    await asyncio.gather(uplink.run(), telemetry.run(), ros.run(), runner.run_loop())

if __name__ == "__main__":
    asyncio.run(main())

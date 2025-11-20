
import asyncio
import random
import time
from dataclasses import dataclass


@dataclass
class TelemetryFrame:
    t: float
    battery: float
    lat: float
    lon: float
    speed: float
    status: str
    error: bool


class TelemetryCollector:
    """
    Small in memory telemetry generator.

    In a real deployment this would subscribe to ROS2 topics or other
    hardware interfaces. For now it synthesizes plausible values which
    are enough to exercise the Merkle and coordinator flows.
    """

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.queue: asyncio.Queue[TelemetryFrame] = asyncio.Queue(maxsize=256)

    def serialize(self, f: TelemetryFrame) -> bytes:
        # A compact, text based format that still stays readable when
        # debugging captured frames.
        return (
            f"{f.t:.3f}|{f.battery:.3f}|{f.lat:.6f}|{f.lon:.6f}|"
            f"{f.speed:.3f}|{f.status}|{int(f.error)}"
        ).encode()

    async def run(self) -> None:
        """
        Background producer that keeps the queue filled with frames.
        """
        while True:
            frame = TelemetryFrame(
                t=time.time(),
                battery=round(0.5 + random.random() * 0.5, 3),
                lat=10.0 + random.random() * 0.01,
                lon=20.0 + random.random() * 0.01,
                speed=round(random.random() * 1.5, 3),
                status="ok",
                error=False,
            )
            try:
                self.queue.put_nowait(frame)
            except asyncio.QueueFull:
                _ = await self.queue.get()
                await self.queue.put(frame)
            await asyncio.sleep(0.25)

    async def drain(self, n: int = 16) -> list[bytes]:
        """
        Consume up to n frames from the queue and return their serialized
        representation. This is what the Merkle builder consumes.
        """
        out: list[bytes] = []
        for _ in range(n):
            f = await self.queue.get()
            out.append(self.serialize(f))
        return out

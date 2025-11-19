import asyncio, time, random
from dataclasses import dataclass

@dataclass
class TelemetryFrame:
    t: float
    battery: float
    lat: float
    lon: float
    speed: float

class TelemetryCollector:
    def __init__(self, cfg):
        self.cfg = cfg
        self.queue = asyncio.Queue(maxsize=256)

    def serialize(self, frame: TelemetryFrame) -> bytes:
        return f"{frame.t:.3f}|{frame.battery:.3f}|{frame.lat:.6f}|{frame.lon:.6f}|{frame.speed:.3f}".encode()

    async def run(self):
        while True:
            frame = TelemetryFrame(
                t=time.time(),
                battery=round(0.5 + random.random()*0.5, 3),
                lat=53.55 + random.random()*0.01,
                lon=10.00 + random.random()*0.01,
                speed=round(random.random()*1.5, 3)
            )
            try:
                self.queue.put_nowait(frame)
            except asyncio.QueueFull:
                _ = await self.queue.get()
                await self.queue.put(frame)
            await asyncio.sleep(0.25)

    async def drain(self, n=16):
        leaves = []
        for _ in range(n):
            f = await self.queue.get()
            leaves.append(self.serialize(f))
        return leaves

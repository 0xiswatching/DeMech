import asyncio, time, random
from dataclasses import dataclass
@dataclass
class TelemetryFrame: t: float; battery: float; lat: float; lon: float; speed: float
class TelemetryCollector:
    def __init__(self, cfg): self.cfg=cfg; self.queue=asyncio.Queue(maxsize=256)
    def serialize(self, f: TelemetryFrame)->bytes:
        return f"{f.t:.3f}|{f.battery:.3f}|{f.lat:.6f}|{f.lon:.6f}|{f.speed:.3f}".encode()
    async def run(self):
        while True:
            fr=TelemetryFrame(time.time(), round(0.5+random.random()*0.5,3), 53.55+random.random()*0.01, 10.0+random.random()*0.01, round(random.random()*1.5,3))
            try: self.queue.put_nowait(fr)
            except asyncio.QueueFull: _=await self.queue.get(); await self.queue.put(fr)
            await asyncio.sleep(0.25)
    async def drain(self, n=16):
        out=[]
        for _ in range(n): f=await self.queue.get(); out.append(self.serialize(f))
        return out

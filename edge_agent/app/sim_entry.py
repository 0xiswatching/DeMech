import asyncio, os
from .simulator.multi import launch_many

if __name__ == "__main__":
    count = int(os.getenv("ROBOT_COUNT","2"))
    coord = os.getenv("COORD_URL","http://localhost:7000")
    asyncio.run(launch_many(count=count, coordinator_url=coord))

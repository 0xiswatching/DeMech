from typing import Dict
from .models import Task
import secrets

class DB:
    tasks: Dict[str, Task] = {}

    @staticmethod
    def create_task(spec: dict, reward: float, deadline_s: int) -> Task:
        tid = secrets.token_hex(8)
        t = Task(id=tid, spec=spec, reward=reward, deadline_s=deadline_s)
        DB.tasks[tid] = t
        return t

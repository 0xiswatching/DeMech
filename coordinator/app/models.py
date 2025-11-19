from pydantic import BaseModel
from typing import Optional, List

class TaskIn(BaseModel):
    spec: dict
    reward: float
    deadline_s: int

class Task(BaseModel):
    id: str
    spec: dict
    reward: float
    deadline_s: int
    assigned: Optional[str] = None
    root: Optional[str] = None
    leaf_hashes: Optional[List[str]] = None

class ReportIn(BaseModel):
    task: str
    root: str
    pk: str
    leaf_hashes: Optional[List[str]] = None

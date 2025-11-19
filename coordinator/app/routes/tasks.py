from fastapi import APIRouter, HTTPException, Query
from ..models import TaskIn, ReportIn
from ..state import DB

router = APIRouter()

@router.post("/create")
def create_task(inp: TaskIn):
    t = DB.create_task(inp.spec, inp.reward, inp.deadline_s)
    return t

@router.get("/next")
def next_task(pk: str = Query(...)):
    for t in DB.tasks.values():
        if t.assigned is None:
            t.assigned = pk
            return t
    return {}

@router.post("/report")
def report(inp: ReportIn):
    t = DB.tasks.get(inp.task)
    if not t:
        raise HTTPException(404, "task not found")
    t.root = inp.root
    t.leaf_hashes = inp.leaf_hashes or []
    return {"ok": True, "attested": True}

@router.get("/proof")
def proof(task: str, index: int = 0):
    t = DB.tasks.get(task)
    if not t:
        raise HTTPException(404, "task not found")
    if not t.leaf_hashes:
        raise HTTPException(400, "no leaf hashes stored for this task")
    if index < 0 or index >= len(t.leaf_hashes):
        raise HTTPException(400, "index out of range")
    # Build siblings from leaf hashes by recomputing tree
    import hashlib
    def h(x: bytes) -> bytes: return hashlib.sha256(x).digest()
    level = [bytes.fromhex(x) for x in t.leaf_hashes]
    tree = [level]
    while len(level) > 1:
        nxt = []
        it = iter(range(0, len(level), 2))
        for i in it:
            a = level[i]
            b = level[i+1] if i+1 < len(level) else a
            nxt.append(h(a + b))
        level = nxt
        tree.append(level)

    # siblings for given index
    idx = index
    siblings = []
    for row in tree[:-1]:
        sib = idx ^ 1
        if sib < len(row):
            siblings.append(row[sib].hex())
        else:
            siblings.append(row[idx].hex())
        idx //= 2
    root_hex = tree[-1][0].hex() if tree and tree[-1] else ""
    return {"leaf": t.leaf_hashes[index], "index": index, "siblings": siblings, "root": root_hex}

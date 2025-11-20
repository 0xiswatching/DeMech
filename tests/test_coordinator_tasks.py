
import sys
from pathlib import Path

# Make repository root importable when tests run from a different cwd.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from coordinator.app import db
from coordinator.app.routes import tasks


def setup_module(module):
    # Start from a clean database for this module.
    db.init_db(drop_existing=True)


def test_create_and_list_task_roundtrip():
    payload = {"payload": {"kind": "test", "value": 1}}
    created = tasks.create_task(payload)
    assert created["id"]
    all_tasks = tasks.list_all_tasks()
    assert any(t["id"] == created["id"] for t in all_tasks)


def test_merkle_build_and_path_roundtrip():
    leaves = [b"one", b"two", b"three"]
    root, tree = tasks._build_merkle(leaves)
    assert isinstance(root, str)
    assert root
    siblings = tasks._merkle_path(tree, 1)
    # Rebuild the path manually and compare roots.
    import hashlib

    h = hashlib.sha256(leaves[1]).digest()
    idx = 1
    for sib_hex in siblings:
        sib = bytes.fromhex(sib_hex)
        if idx % 2 == 0:
            h = hashlib.sha256(h + sib).digest()
        else:
            h = hashlib.sha256(sib + h).digest()
        idx //= 2
    assert h.hex() == root

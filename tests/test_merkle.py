
import hashlib

from edge_agent.app.telemetry.merkle import MerkleBuilder


def test_merkle_root_and_path_roundtrip():
    leaves = [b"a", b"b", b"c", b"d"]
    builder = MerkleBuilder()
    root, tree = builder.build(leaves)
    assert isinstance(root, str)
    assert root
    assert tree
    # Verify path for each leaf.
    for idx, leaf in enumerate(leaves):
        siblings = builder.path(tree, idx)
        # Rebuild the path manually and compare roots.
        h = hashlib.sha256(leaf).digest()
        level_index = idx
        for sib_hex in siblings:
            sib = bytes.fromhex(sib_hex)
            if level_index % 2 == 0:
                h = hashlib.sha256(h + sib).digest()
            else:
                h = hashlib.sha256(sib + h).digest()
            level_index //= 2
        assert h.hex() == root

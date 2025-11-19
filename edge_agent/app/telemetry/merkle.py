import hashlib
from typing import List, Tuple

def _h(x: bytes) -> bytes:
    return hashlib.sha256(x).digest()

class MerkleBuilder:
    """Builds a binary Merkle tree from arbitrary leaves (bytes).
    Leaves are pre-hashed as SHA-256(leaf), internal nodes SHA-256(left||right).
    If odd count, duplicate the last hash."""
    def build(self, leaves: List[bytes]) -> Tuple[str, list[list[str]]]:
        if not leaves:
            return hashlib.sha256(b"\x00").hexdigest(), []
        level = [_h(l) for l in leaves]
        tree = [ [h.hex() for h in level] ]
        while len(level) > 1:
            nxt = []
            row = []
            it = iter(range(0, len(level), 2))
            for i in it:
                a = level[i]
                b = level[i+1] if i+1 < len(level) else a
                nxt.append(_h(a + b))
            level = nxt
            tree.append([h.hex() for h in level])
        return level[0].hex(), tree

    @staticmethod
    def path(tree: list[list[str]], index: int) -> list[str]:
        """Return Merkle siblings for a leaf index given a tree as produced by build()."""
        siblings = []
        idx = index
        for row in tree[:-1]:
            is_last = idx ^ 1
            if is_last < len(row):
                siblings.append(row[is_last])
            else:
                siblings.append(row[idx]) # duplicate if missing
            idx //= 2
        return siblings

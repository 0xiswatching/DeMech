import hashlib
from typing import List, Tuple
_h=lambda x: hashlib.sha256(x).digest()
class MerkleBuilder:
    def build(self, leaves: List[bytes])->Tuple[str, list[list[str]]]:
        if not leaves: return hashlib.sha256(b'\x00').hexdigest(), []
        level=[_h(l) for l in leaves]; tree=[[h.hex() for h in level]]
        while len(level)>1:
            nxt=[]; it=iter(range(0,len(level),2))
            for i in it:
                a=level[i]; b=level[i+1] if i+1<len(level) else a; nxt.append(_h(a+b))
            level=nxt; tree.append([h.hex() for h in level])
        return level[0].hex(), tree
    @staticmethod
    def path(tree: list[list[str]], index: int)->list[str]:
        siblings=[]; idx=index
        for row in tree[:-1]:
            sib=idx^1; siblings.append(row[sib] if sib<len(row) else row[idx]); idx//=2
        return siblings

from fastapi import APIRouter, HTTPException, Query
import time, hashlib
router=APIRouter()
DB={}; RATE={}; LIMIT_R=5; INTERVAL=1.0
def allow(pk:str)->bool:
    now=time.time(); tokens,last=RATE.get(pk,(LIMIT_R,now))
    tokens=min(LIMIT_R, tokens + (now-last)*LIMIT_R/INTERVAL); last=now
    if tokens<1.0: RATE[pk]=(tokens,last); return False
    RATE[pk]=(tokens-1.0,last); return True
@router.post('/create')
def create(inp: dict):
    import secrets; tid=secrets.token_hex(8); DB[tid]={'id':tid, **inp}; return DB[tid]
@router.get('/next')
def nxt(pk: str=Query(...)):
    if not allow(pk): raise HTTPException(429,'rate limit')
    for t in DB.values():
        if not t.get('assigned'): t['assigned']=pk; return t
    return {}
@router.post('/report')
def report(inp: dict):
    pk=inp.get('pk','anon')
    if not allow(pk): raise HTTPException(429,'rate limit')
    t=DB.get(inp.get('task'))
    if not t: raise HTTPException(404,'task not found')
    t['root']=inp.get('root'); t['leaf_hashes']=inp.get('leaf_hashes',[]); return {'ok':True,'attested':True}
@router.get('/proof')
def proof(task: str, index: int=0):
    def h(x:bytes): return hashlib.sha256(x).digest()
    t=DB.get(task); 
    if not t: raise HTTPException(404,'task not found')
    leaves=t.get('leaf_hashes') or []
    if not leaves: raise HTTPException(400,'no leaf hashes stored for this task')
    if index<0 or index>=len(leaves): raise HTTPException(400,'index out of range')
    level=[bytes.fromhex(x) for x in leaves]; tree=[level]
    while len(level)>1:
        nxt=[]; it=iter(range(0,len(level),2))
        for i in it:
            a=level[i]; b=level[i+1] if i+1<len(level) else a; nxt.append(h(a+b))
        level=nxt; tree.append(level)
    idx=index; siblings=[]
    for row in tree[:-1]:
        sib=idx^1; siblings.append((row[sib] if sib<len(row) else row[idx]).hex()); idx//=2
    root_hex=tree[-1][0].hex() if tree and tree[-1] else ''
    return {'leaf': leaves[index], 'index': index, 'siblings': siblings, 'root': root_hex}
@router.post('/complete')
def complete(inp: dict):
    tid=inp.get('task'); 
    if tid not in DB: raise HTTPException(404,'task not found')
    return {'paid':True,'task':tid}

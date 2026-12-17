"""Evaluator-only independent decoder for Phase36 descriptors. Never imported by learner."""
from __future__ import annotations
from collections import deque
from phase32.oracle import decode as decode34

def decode36(desc,init):
    if not isinstance(desc,(tuple,list)) or not desc: raise ValueError('bad descriptor')
    t=desc[0]
    if t=='gated_ctr':
        _,perm,n,k,b,ih=desc
        def step(st,u):
            c=st; r=perm[u]
            if r==0: c=(c+1)%n
            elif r==1: c=(c+b)%n
            elif r==2: c=0
            return c, (1 if (r==3 and c<k) else 0)
        return ih,step
    if t=='affine_ctr':
        _,perm,n,k,M,C,ih=desc
        def step(st,u):
            h=st; r=perm[u]
            if r==0: h=(M*h+C)%n
            elif r==1: h=(h-2)%n
            elif r==2: h=0
            else: h=(h+3)%n
            return h, (1 if h<k else 0)
        return ih,step
    if t=='periodic_ctr':
        _,perm,K,B,C,istart,ireset=desc
        def step(st,u):
            x,h=st; r=perm[u]
            if r==0:
                h=(h+1)%K
                x=B if h==0 else x+C
            elif r==1: x=ireset
            elif r==2: x=0
            return (x,h), x
        return (istart,0),step
    return decode34(tuple(desc) if isinstance(desc,list) else desc,init)

def is_equiv36(world,desc,truth,tapes,max_pairs=50000,tickfn=None):
    try: mem,step=decode36(desc,world['init'][0])
    except Exception: return False,False
    for tape,yy in zip(tapes,truth):
        st=mem
        for a,y in zip(tape,yy):
            z=step(st,a)
            if z is None: return False,False
            st,out=z
            if out!=y: return False,False
    from phase28.bench import worlds
    real0=tuple(world['init']); q=deque([(real0,mem)]); seen={(real0,mem)}
    while q:
        real,mm=q.popleft()
        for a in range(4):
            rn=(tickfn or worlds.tick)(world,real,a); z=step(mm,a)
            if z is None: return False,False
            nm,out=z
            if out!=rn[0] or not (isinstance(out,int) and 0<=out<2**53): return False,False
            pair=(rn,nm)
            try: hash(pair)
            except Exception: return False,True
            if pair not in seen:
                seen.add(pair); q.append(pair)
                if len(seen)>max_pairs: return False,True
    return True,False

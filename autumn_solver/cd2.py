from common import *
from cd import CDSolver
from collect import Curious
import numpy as np
class CD2(CDSolver):
    """Explore in several long episodes, then re-run in the test world the episode that exercised the most
    distinct effects (each effect repeated, since changes often need a few repetitions to switch on)."""
    L=46; E=3
    def __init__(s,seed=0,refit=(25,46,70,92)):
        s.ex=Curious(seed,refit); s.eps=[]; s.k=0; s.ph='i'; s.info={}; s.a=None; s.K=s.L*s.E
    def act(s,obs):
        if s.ph!='i': return super().act(obs)
        f=frames(obs)
        if s.a is None or s.a=='reset':
            if s.a is None: s.bg=bgcolor(f[-1])
            s.eps.append([(None,f[-1])])
        else:
            p=s.eps[-1][-1][1]; s.ex.feedback(any(x!=p for x in f)); s.ex.per=len(f)
            for i,g in enumerate(f): s.eps[-1].append((s.a if i==0 else 'noop',g))
        if s.k>=s.K: 
            s.pick(); s.ph='t0'; return 'go-to-test'
        s.k+=1
        s.a='reset' if s.k%s.L==0 and s.k<s.K else s.ex.choose(s.eps,s.bg)
        return s.a
    def pick(s):
        from learn import Memory,pact,code
        M=Memory(s.bg); M.build(s.eps); best=None
        for e in s.eps:
            T=M.build([e],len(M.pal)); n={}
            for st,a,U,C in T:
                ak=a[0] if a[0]!='click' else 'click%d'%int(st.g[a[2],a[1]]) if a[1]<st.n and a[2]<st.n else 'x'
                ks=set((ak,int(c),int(u)) for c,u in zip(st.g[U>0],U[U>0]) if u!=41)|set((ak,int(c),'new') for c in C[C>0])
                if not ks and ak!='noop': ks={(ak,'idle')}
                for q in ks: n[q]=n.get(q,0)+1
            v=sum(min(c,6)**.6*(0.4 if q[-1]=='idle' else 1) for q,c in n.items())
            if best is None or v>best[0]: best=(v,e)
        s.rec=best[1]; lim=s.MAXS-s.k-12; s.rec=s.rec[:lim]

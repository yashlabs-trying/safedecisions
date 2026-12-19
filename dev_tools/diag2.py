import json,sys
from split import DEV
from harness import DATA,run
from mfp import *
def truth(w,acts):
    class S:
        def __init__(s): s.k=0; s.f=[]
        def act(s,ob):
            s.f+=frames(ob)[-1:]
            if s.k>=len(acts): return None
            s.k+=1; return acts[s.k-1]
    s=S(); run(w,'planning',s,max_inter=400,stack=False); return s.f
def show(gs,pal):
    for y in range(len(gs[0])): print('  '.join(''.join('.' if v==0 else chr(64+int(v)) for v in g[y]) for g in gs))
if __name__=='__main__':
  for w in sys.argv[1].split(','):
    s=MFPSolver(); r=run(w,'mfp',s,max_inter=300); acts=[a for a,_ in s.obs[1:]]; F=truth(w,acts); M=s.M; m=s.m
    nv=next(i for i,(a,g) in enumerate(s.obs) if any('mask' in q for q in g))
    G=[M.enc(f) for f in F]; K=m.K; st=M.start(G[0],K); print(w,r['reward'],r['info'],'first masked',nv,'pal',dict(enumerate(M.pal)))
    nb=0
    for i,a in enumerate(acts):
        pa=pact(a); U,C=match(st,G[i+1]); p=m.step(st,pa); bad=(p.g!=G[i+1]).sum(); tr=advance(st,pa,U,C,G[i+1])
        if bad and nb<int(sys.argv[2]): nb+=1; print('step',i+1,a,'wrong cells',bad,'G:',st.G); show([st.g,p.g,G[i+1]],M.pal)
        st=tr
    if len(sys.argv)>3: print(m.describe(M.pal))

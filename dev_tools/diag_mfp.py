import json,yaml,sys
from split import DEV
from harness import DATA,run
import numpy as np
cd=yaml.safe_load(open(DATA+'/color_dict.yaml'))
from common import frames
for w in DEV:
    d=json.load(open(f'{DATA}/prompts/{w}_mfp.json')); ans=json.load(open(f'{DATA}/answers/{w}_mfp.json'))
    o=d['observations']; n=len(o[0]['masked_grid'])
    acts=[(x.get('action') or {}).get('type','start') if (x.get('action') or {}).get('type')!='click' else f"click {x['action']['x']} {x['action']['y']}" for x in o]
    res={}
    for seed in (0,):
        class S:
            def __init__(s): s.k=0; s.f=[]
            def act(s,ob):
                s.f+=frames(ob)[-1:]
                if s.k==0: s.k=1; return 'go-to-test'
                if s.k>=len(acts): return None
                s.k+=1; return acts[s.k-1]
        s=S(); run(w,'planning',s,seed=seed); F=s.f
        # planning obs contains render,goal,mask: first grid is render -> recompute
    class S2(S):
        def act(s,ob):
            s.f+=frames(ob)[:1]
            if s.k==0: s.k=1; return 'go-to-test'
            if s.k>=len(acts): return None
            s.k+=1; return acts[s.k-1]
    s=S2(); run(w,'planning',s); F=s.f[1:]
    inv={}
    vis=[]
    for i,(x,f) in enumerate(zip(o,F)):
        g=[[cd.get(c) for c in r] for r in x['masked_grid']]
        vis.append(sum(1 for y in range(n) for z in range(n) if x['masked_grid'][y][z]!=0 and g[y][z]!=f[y][z]))
    fin=F[len(o)-1] if len(F)>=len(o) else None
    m=[(y,z) for y in range(n) for z in range(n) if o[-1]['masked_grid'][y][z]==0]
    h=[]
    for c in d['choices']:
        c_=np.array(c); 
        full=c_.shape==(n,n)
        h.append(sum(1 for i,(y,z) in enumerate(m) if fin and cd.get(int(c_[y,z] if full else c_.ravel()[i]))!=fin[y][z]))
    print(w,'ans',ans,'oracle-ham',h,'shape',np.array(d['choices'][0]).shape,'visible-mismatch first/last',vis[:3],sum(vis),len(F),len(o))

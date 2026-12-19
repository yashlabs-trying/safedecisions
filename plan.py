import json,heapq,time
from collect import Col
from common import *
from learn import *
ACT=[(a,-1,-1) for a in ARR]+[('noop',-1,-1)]
def astr(a): return f'click {a[1]} {a[2]}' if a[0]=='click' else a[0]
@nb.njit(cache=True)
def _h(g,goal,mask,conv):
    """mismatched goal cells + distance of the nearest usable object (or of one that can turn into it)"""
    n=g.shape[0]; v=0.0; used=np.zeros((n,n),np.int8)
    for y in range(n):
        for x in range(n):
            if not mask[y,x] or g[y,x]==goal[y,x]: continue
            v+=1.0; c=goal[y,x]
            if c==0: continue
            best=60.0; by=-1; bx=-1
            for u in range(n):
                for w in range(n):
                    k=g[u,w]
                    if k==0: continue
                    if k==c:
                        if mask[u,w] and goal[u,w]==c: continue
                        d=0.0
                    elif conv[c,k]: 
                        d=5.0
                    else: continue
                    d+=abs(u-y)+abs(w-x)+8*used[u,w]
                    if d<best: best=d; by=u; bx=w
            if by>=0: used[by,bx]=1
            v+=min(best,40.0)*.02 if by>=0 else 1.0
    return v
class Planner:
    def __init__(s,m,goal,mask,seed=0):
        s.m=m; s.goal=goal; s.mask=mask; s.n=goal.shape[0]; s.r=np.random.RandomState(seed)
        s.gy,s.gx=np.nonzero(mask); s.need={c:np.argwhere(mask&(goal==c)) for c in np.unique(goal[mask]) if c}
        s.off=sorted({(c,dx,dy) for c,typ,dx,dy,t in m.cre if typ=='click' and (len(t.cls)>1 or t.cls[0]==1)})
        s.conv=np.zeros((m.K,m.K),np.bool_)
        for k,t in m.trees.items():
            for u in t.cls:
                if u>=1000: s.conv[(int(u)-1000)//100,k]=True
                elif u>=100: s.conv[int(u)-100,k]=True
        s.atoms={}
        s.cellclick={c for c,t in m.trees.items() if t.used&{'ck','scc','ecl'}}
        s.arrows_matter=any(any(u.startswith('A:') or u in('lr','ud','sna') or u.startswith(('la','md','mv')) for u in t.used) for t in list(m.trees.values())+[q[4] for q in m.cre])
    def ok(s,g): return not (g!=s.goal)[s.mask].any()
    def h(s,g): return float(_h(g,s.goal,s.mask,s.conv))
    def actions(s,st):
        g=st.g; n=s.n; A=[ACT[4]]
        if s.arrows_matter: A+=ACT[:4]
        bad=(g!=s.goal)&s.mask; L,k=label(g,True); cl=set()
        for l in range(1,k+1):
            ys,xs=np.nonzero(L==l); c=int(g[ys[0],xs[0]])
            if c in s.cellclick and len(ys)>1:
                ix=[i for i in range(len(ys)) if bad[ys[i],xs[i]]]; r=[i for i in range(len(ys)) if not bad[ys[i],xs[i]]]
                s.r.shuffle(ix); s.r.shuffle(r); ix=ix[:10]+r[:3]
            else: ix=[len(ys)//2]
            for i in ix: cl.add((int(xs[i]),int(ys[i])))
        if len(cl)>40: cl=set(list(cl)[:40])
        ys,xs=np.nonzero(bad); o=list(range(len(ys))); s.r.shuffle(o)
        for c,dx,dy in s.off:
            j=0
            for i in o:
                if s.goal[ys[i],xs[i]]!=c: continue
                for up in (0,1,2,int(s.r.randint(0,n))):
                    for side in ((0,) if up else (0,-1,1)):
                        x=int(xs[i])-dx+side; y=int(ys[i])-dy-up
                        if 0<=x<n and 0<=y<n: cl.add((x,y))
                j+=1
                if j>=4: break
        for _ in range(2):
            f=np.argwhere(g==0)
            if len(f): y,x=f[s.r.randint(len(f))]; cl.add((int(x),int(y)))
        return A+[('click',x,y) for x,y in cl]
    def key(s,st): G=st.G; return hash((st.g.tobytes(),G['ls'],G['la'],G['lr'],G['ud'],G['par'],G['lc'],G['md'],G['mv'],G['lb']))
    def search(s,st,maxd,tlim,nodes=10**9):
        t0=time.time(); h0=s.h(st.g); best=(h0,0,[]); Q=[(h0,0,0,st,None)]; seen={s.key(st):1}; cnt=0; par={}
        s.exp=0
        while Q and time.time()-t0<tlim and s.exp<nodes:
            f,_,d,u,pt=heapq.heappop(Q); s.exp+=1
            for a in s.actions(u):
                reps=[1] if a[0]!='noop' else [1,40]
                for rep in reps:
                    v=u; seq=[]; hit=False
                    for q in range(rep):
                        if d+len(seq)>=maxd: break
                        w=s.m.step(v,a); seq.append(a); ch=(w.g!=v.g).any(); v=w
                        if s.ok(v.g): hit=True; break
                        if rep>1 and q>2 and ch and q%3==0: break
                    if not seq: continue
                    np_=(pt,seq)
                    if hit: return s.unroll(np_),0.0
                    if d+len(seq)>=maxd: continue
                    k=s.key(v); c=seen.get(k,0)
                    if c>=(1 if rep==1 else 2): continue
                    seen[k]=c+1; hv=s.h(v.g); cnt+=1
                    if hv<best[0]-1e-9: best=(hv,d+len(seq),np_)
                    heapq.heappush(Q,(hv+.04*(d+len(seq))+(0 if s.novel(v.g,hv) else .8),cnt,d+len(seq),v,np_))
        return (s.unroll(best[2]) if best[2] else None),best[0]
    def novel(s,g,hv):
        """does this state show any (cell, colour) fact unseen among states with equal progress and inventory?"""
        k=(int(hv),np.bincount(g.ravel(),minlength=s.m.K).tobytes()); A=s.atoms.get(k)
        if A is None: A=s.atoms[k]=np.zeros((s.m.K,s.n,s.n),bool); new=True
        else: new=False
        Y,X=np.indices(g.shape); q=A[g,Y,X]; r=new or not q.all(); A[g,Y,X]=True; return r
    def check(s,st,acts):
        """does this action list still reach the goal from st?"""
        for i,a in enumerate(acts):
            st=s.m.step(st,a)
            if s.ok(st.g): return i+1
        return 0
    def unroll(s,p):
        o=[]
        while p: o=p[1]+o; p=p[0]
        return o
class PlanSolver:
    def __init__(s,K=290,seed=0,rs=60,budget=205,tlim=90): s.c=Col(K,seed,rs); s.ph='i'; s.info=dict(mode='',replans=0); s.k=0; s.B=budget; s.T=tlim; s.spent=0; s.nfit=0; s.nextfit=1; s.tot=0
    def act(s,o):
        if s.ph=='i':
            a=s.c.act(o)
            if a is not None: return a
            s.ph='s'; return 'go-to-test'
        if s.ph=='s': s.setup(o)
        else: s.observe(o)
        if s.k>=s.B: return 'quit'
        s.k+=1; a=s.decide(); s.last=a; return astr(a)
    def setup(s,o):
        d=json.loads(o[o.index('{"render"'):]); g0=tuple(map(tuple,d['render'])); s.ph='t'
        s.M=Memory(s.c.bg); s.goalc=d['goal']; mk=np.array(d['highlight_mask']).astype(bool)
        s.q=[]
        # episodic memory: has a visited frame already satisfied the goal?
        best=None; ys,xs=np.nonzero(mk)
        for e in s.c.eps:
            if e[0][1]!=g0: continue
            for i,(_,g) in enumerate(e):
                if i and (best is None or i<len(best)) and all(g[y][x]==d['goal'][y][x] for y,x in zip(ys,xs)): best=[pact(a) for a,_ in e[1:i+1]]; break
        s.live=[(None,g0)]; s.fit(); s.goal=s.M.enc(d['goal']); s.mask=mk
        if len(s.M.pal)!=s.m.K: s.fit()
        g=s.st.g; q=s.mask&(g!=s.goal)&(g!=0)&(s.st.under==0); s.st.under[q]=s.goal[q]
        if best and len(best)<=s.B: s.q=best; s.info['mode']='memory'; s.pred=None
    def fit(s):
        for r in s.goalc:
            for c in r:
                if c not in s.M.pal: s.M.pal.append(c)
        eps=s.c.eps+[s.live]; [s.M.enc(g) for e in eps for _,g in e]
        t=time.time(); T=s.M.build(eps); s.st=s.M.last if len(s.live)>1 else s.M.start(s.M.enc(s.live[0][1]),len(s.M.pal)); s.m=Model(len(s.M.pal)).fit(T); s.spent+=time.time()-t; s.sur=0
    full=False
    def observe(s,o):
        if 'render' not in o: return
        d=json.loads(o[o.index('{"render"'):]); g=tuple(map(tuple,d['render'])); s.live.append((astr(s.last),g))
        if any(c not in s.M.pal for r in g for c in r): s.fit(); s.q=[]; return
        h=s.M.enc(g); U,C=match(s.st,h); pr=s.m.step(s.st,s.last); s.st=advance(s.st,s.last,U,C,h)
        if (pr.g!=h).any():
            s.sur+=1; s.tot+=1
            if s.info['mode']!='memory':
                s.info['replans']+=1
                if s.full and s.q:
                    k=Planner(s.m,s.goal,s.mask).check(s.st,s.q); s.q=s.q[:k] if k else []
                else: s.q=[]
    def decide(s):
        if s.q: return s.q.pop(0)
        s.info['mode']='search'
        if s.sur>=s.nextfit and s.spent<s.T*2: s.fit(); s.nfit+=1; s.nextfit=min(40,max(1,int(1.6**s.nfit)))
        left=s.B-s.k+1; P=Planner(s.m,s.goal,s.mask,seed=s.k)
        tl=min(20,max(1.5,(s.T-s.spent)/4)) if s.spent<s.T*2 else .25
        t=time.time(); p,h=P.search(s.st,left,tl); s.spent+=time.time()-t
        s.info.update(h=round(h,2),exp=P.exp,spent=round(s.spent,1))
        s.full=bool(p and h==0)
        if p and h==0: s.q=p[1:]; s.info['plans']=s.info.get('plans',0)+1; return p[0]
        if p and h<P.h(s.st.g)-.01: s.q=p[1:max(1,len(p))]; return p[0]
        A=P.actions(s.st); return A[P.r.randint(len(A))]

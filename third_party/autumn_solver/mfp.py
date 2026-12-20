import json,re
from collect import Col
from common import *
from learn import *
class MFPSolver:
    def __init__(s,K=270,seed=0,rs=60,N=120,thr=.45,lams=(.7,.45,1.1)): s.c=Col(K,seed,rs); s.ph='i'; s.obs=[]; s.info={}; s.N=N; s.lams=lams; s.thr=thr; s.i=0
    def abst(s): s.ph='a'; return 'step'
    def act(s,o):
        if s.ph=='a': return None   # abstain: official loop just idles on 'step' for 0 reward
        if s.ph=='i':
            a=s.c.act(o)
            if a is not None: return a
            s.ph='t'; return 'go-to-test'
        d=json.loads(o[o.index('{"video'):]); s.obs.append((d['action_took'],d['render']))
        if d['is_finished']: 
            s.ch=d['choices']; c=s.decide(); return s.abst() if c is None else f'choose_option_{c}'
        return 'step'
    def decide(s):
        M=Memory(s.c.bg); vis=[]
        for a,g in s.obs:
            if any('mask' in r for r in g): break
            vis.append((a,tuple(map(tuple,g))))
        vis[0]=(None,vis[0][1]); eps=s.c.eps+[vis]
        for c in s.ch:
            for r in c:
                for x in r:
                    if x!='mask' and x not in M.pal: M.pal.append(x)
        for a,g in s.obs[len(vis):]: 
            for r in g:
                for x in r:
                    if x!='mask' and x not in M.pal: M.pal.append(x)
        [M.enc(g) for e in eps for _,g in e]; K=len(M.pal); ix={c:i for i,c in enumerate(M.pal)}
        T=M.build(eps,K); st=M.last; s.M=M; MS=[Model(K,l).fit(T,seed=i) for i,l in enumerate(s.lams)]; s.m=MS[0]; [m.adapt(T[-(len(vis)-1):]) for m in MS if len(vis)>3]; rng=np.random.default_rng(0)
        P=[st]*s.N; who=[MS[i%len(MS)] for i in range(s.N)]; W=np.ones(s.N)/s.N; mask=None
        for a,g in s.obs[len(vis):]:
            mask=np.array([[x=='mask' for x in r] for r in g]); G=np.array([[ix.get(x,0) for x in r] for r in g],np.int8); pa=pact(a); Q=[];e=[]
            cache={}
            for p,m in zip(P,who):
                q=m.step(p,pa,rng); bad=(q.g!=G)&~mask; e.append(bad.sum())
                if bad.any():
                    q.g=np.where(mask,q.g,G)
                Q.append(q)
            e=np.array(e); W=W*np.exp(-.7*np.minimum(e-e.min(),12)); W/=W.sum(); P=Q
            if 1/(W**2).sum()<s.N/2: k=rng.choice(s.N,s.N,p=W); P=[P[i] for i in k]; who=[who[i] for i in k]; W=np.ones(s.N)/s.N
        C=[np.array([[ix.get(x,0) if x!='mask' else -1 for x in r] for r in c]) for c in s.ch]
        my,mx=np.nonzero(mask)
        def cut(c):
            if c.shape==mask.shape: return c[mask]
            return c.ravel()
        S=np.zeros(len(C))
        for p,w in zip(P,W):
            h=np.array([(cut(c)!=p.g[mask]).sum() for c in C]); S+=w*np.exp(-1.2*h)
        s.ham=[min((cut(c)!=p.g[mask]).sum() for p in P) for c in C]
        s.sb={b:[float(sum(w*np.exp(-b*(cut(c)!=p.g[mask]).sum()) for p,w in zip(P,W))) for c in C] for b in (.8,1.2,2.,3.)}
        S=S+.004; pr=S/S.sum(); b=int(pr.argmax()); s.pr=pr
        s.info=dict(p=[round(float(x),2) for x in pr],ham=[int(h) for h in s.ham],T=len(s.obs),pick=b,mix=list(s.m.mix),sb=s.sb)
        return b if pr[b]>=s.thr else None

from common import *
import numpy as np
class Curious:
    """Model-based curiosity: periodically refit, imagine short action sequences, run the one expected to
    reach the most never-seen object contexts. Falls back to least-tried probes."""
    def __init__(s,seed=0,refit=(30,70,130,200),per=8): s.r=np.random.RandomState(seed); s.ex=Explorer(seed); s.ctx={}; s.m=None; s.refit=refit; s.k=0; s.plan=[]; s.per=per; s.kind={}; s.cellc={}
    def contexts(s,g,act):
        from world import label,_L5
        L,k=label(g,True); out=[]
        if k>60: return out
        for c,sig in _L5(g,L,k,s.stat): out.append((c,act,sig))
        return out
    def note(s,g,act):
        for q in s.contexts(g,act): s.ctx[q]=s.ctx.get(q,0)+1
    def fit(s,eps,bg):
        from learn import Memory,Model
        import world
        M=Memory(bg); T=M.build(eps); s.M=M; s.m=Model(len(M.pal)).fit(T); s.st=M.last
        s.statset=set(world.STATIC); s.stat=np.array([c in world.STATIC for c in range(len(M.pal))]); s.ctx={}
        for st,a,U,C in T: s.note(st.g,a[0])
    def choose(s,eps,bg):
        g=eps[-1][-1][1]; s.k+=1
        if len(eps[-1])==1: s.plan=[]; s.ex.started=1; return 'noop'
        if s.k in s.refit: s.fit(eps,bg)
        # alternate imagination with plain least-tried probing
        if s.m is None or (not s.plan and s.r.rand()<.4): return s.probe(g,bg)
        if not s.plan:
            if {c for _,q in eps[-1] for r in q for c in r}-set(s.M.pal): s.fit(eps,bg)
            from learn import pact
            from world import State
            s.track(eps); best=None
            for j in range(24):
                st=s.st; seq=[]; v=0.0; loc=set()
                for d in range(6):
                    a=s.ranact(st); seq.append(a)
                    for f in range(s.per):
                        key=a[0] if f==0 else 'noop'
                        if f<3 or f==s.per-1:
                            for q in s.contexts(st.g,key):
                                if q not in loc: loc.add(q); v+=.9**d/(1+3*s.ctx.get(q,0))
                        st=s.m.step(st,a if f==0 else ('noop',-1,-1),s.r_())
                if best is None or v/len(seq)>best[0]: best=(v/len(seq),seq)
            s.plan=[x[0] if x[0]!='click' else f'click {x[1]} {x[2]}' for x in best[1][:3]]
        return s.plan.pop(0)
    def r_(s): return None
    def ranact(s,st):
        from world import ARR
        u=s.r.rand(); n=st.n
        if u<.45: return (ARR[s.r.randint(4)],-1,-1)
        if u<.55: return ('noop',-1,-1)
        ys,xs=np.nonzero(st.g) if u<.85 else np.nonzero(st.g==0)
        if len(ys)==0: return ('noop',-1,-1)
        i=s.r.randint(len(ys)); return ('click',int(xs[i]),int(ys[i]))
    def track(s,eps):
        s.st=s.M.start(s.M.enc(eps[-1][0][1]),s.m.K)
        from learn import pact,match,advance
        for a,g in eps[-1][1:]:
            h=s.M.enc(g); a=pact(a); U,C=match(s.st,h); s.st=advance(s.st,a,U,C,h)
    def probe(s,g,bg):
        a=s.ex.choose(g,bg)
        if a.startswith('click') :
            # spread clicks over different cells of the same colour
            p=a.split(); x,y=int(p[1]),int(p[2]); c=g[y][x]
            if c!=bg:
                cs=[(i,j) for j,r in enumerate(g) for i,q in enumerate(r) if q==c]; m=min(s.cellc.get((c,q),0) for q in cs); cs=[q for q in cs if s.cellc.get((c,q),0)==m]
                x,y=cs[s.r.randint(len(cs))]; s.cellc[(c,(x,y))]=s.cellc.get((c,(x,y)),0)+1; a=f'click {x} {y}'
        return a
    def feedback(s,ch): s.ex.feedback(ch)
class Col:
    """explore K actions with given reset period"""
    def __init__(s,K,seed=0,rs=60,curious=True): s.K=K;s.ex=Curious(seed);s.eps=[];s.k=0;s.rs=rs;s.a=None
    def act(s,o):
        f=frames(o)
        if s.a is None or s.a=='reset': s.eps.append([(None,f[-1])]); s.bg=bgcolor(f[-1]) if s.a is None else s.bg
        else:
            p=s.eps[-1][-1][1]; s.ex.feedback(any(x!=p for x in f)); s.ex.per=len(f)
            for i,g in enumerate(f): s.eps[-1].append((s.a if i==0 else 'noop',g))
        if s.k>=s.K: return None
        s.k+=1
        if s.k%s.rs==0: s.a='reset'
        else: s.a=s.ex.choose(s.eps,s.bg)
        return s.a

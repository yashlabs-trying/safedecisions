"""MDL decision-tree learner for particle updates and for object creation."""
import numpy as np, math
from world import *
from world import _sig
def ent(c):
    t=c.sum(-1,keepdims=True); 
    with np.errstate(divide='ignore',invalid='ignore'): p=np.where(c>0,c*np.log2(np.where(t>0,t,1)/np.where(c>0,c,1)),0)
    return p.sum(-1)
class Tree:
    """Binary tests (name,op,value). Split only when bits saved > description cost."""
    def __init__(s,names,kinds,costs,lam=1.0,maxd=9): s.names=names;s.kinds=kinds;s.costs=costs;s.lam=lam;s.maxd=maxd
    def expand(s,X):
        T=[];cols=[];cs=[]
        for j in range(X.shape[1]):
            v=X[:,j]; u=np.unique(v)
            if len(u)<2: continue
            if s.kinds[j]=='b': T.append((j,0,u[-1])); cols.append(v==u[-1]); cs.append(s.costs[j]); continue
            if len(u)>40: u=np.unique(np.concatenate([u[:15],np.quantile(u,np.linspace(0,1,25)).astype(int)]))
            for q in u: T.append((j,0,q)); cols.append(v==q); cs.append(s.costs[j]+(.5 if s.kinds[j]=='n' else 0))
            if s.kinds[j]=='n' and len(u)>2:
                for q in u[:-1]: T.append((j,1,q)); cols.append(v<=q); cs.append(s.costs[j])
        if not T: return T,np.zeros((len(X),0),np.float32),np.zeros(0)
        return T,np.stack(cols,1).astype(np.float32),np.array(cs)
    def fit(s,X,y,w):
        s.cls=np.unique(y); yi=np.searchsorted(s.cls,y); Y=np.zeros((len(y),len(s.cls)),np.float32); Y[np.arange(len(y)),yi]=w
        s.T,B,cs=s.expand(X); s.nodes=[]
        pen=s.lam*(math.log2(max(2,len(set(t[0] for t in s.T))))+1)+cs
        def build(idx,d):
            c=Y[idx].sum(0); me=len(s.nodes); s.nodes.append(None); H=ent(c)
            if d<s.maxd and H>1e-6 and B.shape[1]:
                b=B[idx]; one=b.T@Y[idx]; gain=H-ent(one)-ent(c-one)-pen
                k=int(gain.argmax())
                if LOOK and H>25 and len(idx)<9000 and gain[k]<.6*H and d<6:
                    # two-step lookahead for interactions no single test reveals
                    def two(j):
                        m=b[:,j]>0; t=H-pen[j]
                        for q in (m,~m):
                            if not q.any(): return -1.0
                            cq=Y[idx[q]].sum(0); hq=ent(cq); o_=b[q].T@Y[idx[q]]; g2=hq-ent(o_)-ent(cq-o_)-pen; t-=hq-max(0.0,float(g2.max()))
                        return t
                    cand=[int(j) for j in np.argsort(cs+(-1e-3*gain/max(H,1)))[:400] if 0<one[j].sum()<c.sum()][:60]
                    g0=two(k); bj,bg=k,g0+20
                    for j in cand:
                        z=two(j)
                        if z>bg: bj,bg=j,z
                    if bj!=k: k=bj; gain[k]=max(gain[k],bg)
                if gain[k]>0:
                    m=b[:,k]>0
                    if m.any() and not m.all():
                        l=build(idx[m],d+1); r=build(idx[~m],d+1); s.nodes[me]=(s.T[k],l,r,c); return me
            s.nodes[me]=(None,0,0,c); return me
        build(np.arange(len(y)),0); s.used={s.names[n[0][0]] for n in s.nodes if n[0]}
        return s
    def bits(s):
        b=0.0; nf=math.log2(max(2,len(s.names)))+1
        for t,l,r,c in s.nodes:
            if t is None: b+=float(ent(c))+ (0 if len(s.nodes)==1 and (c>0).sum()<2 else 1)
            else: b+=s.lam*(nf+s.costs[t[0]])
        return b
    def apply(s,get,m):
        """leaf index for m rows; get(name)->int or (m,) array"""
        out=np.zeros(m,np.int32); st=[(0,np.arange(m))]
        while st:
            i,ix=st.pop(); t=s.nodes[i][0]
            if t is None: out[ix]=i; continue
            v=get(s.names[t[0]])
            if np.ndim(v)==0: st.append((s.nodes[i][1] if (v==t[2] if t[1]==0 else v<=t[2]) else s.nodes[i][2],ix)); continue
            q=(v[ix]==t[2]) if t[1]==0 else (v[ix]<=t[2]); a=ix[q]; b=ix[~q]
            if len(a): st.append((s.nodes[i][1],a))
            if len(b): st.append((s.nodes[i][2],b))
        return out
    def dist(s,i): c=s.nodes[i][3]; return c/c.sum()
    def show(s,i=0,ind='',f=str):
        t,l,r,c=s.nodes[i]
        if t is None: return ind+', '.join(f'{f(int(s.cls[j]))}:{c[j]:.1f}' for j in np.argsort(-c) if c[j]>0)[:150]+'\n'
        return ind+f"if {s.names[t[0]]}{'==' if t[1]==0 else '<='}{t[2]}:\n"+s.show(l,ind+'  ',f)+ind+'else:\n'+s.show(r,ind+'  ',f)
def code(u,pal=None):
    if u==41: return 'stay'
    if u==99: return 'vanish'
    if u>=1000: return code((u-1000)%100)+'+'+code(100+(u-1000)//100,pal)
    if u>=100: return 'become '+(pal[u-100] if pal else str(u-100))
    return f'move({(u-1)//9-4},{(u-1)%9-4})'
PW=0.5
LOOK=False
class Model:
    mix={}; cases={}
    def __init__(s,K,lam=.7): s.K=K; s.lam=lam; s.F=featlist(K); s.names=[f[0] for f in s.F]; s.kinds=[f[1] for f in s.F]; s.costs=[f[2] for f in s.F]
    def fit(s,trs,maxrows=6000,seed=0):
        """trs: list of (state, action, U, C)"""
        K=s.K; r=np.random.RandomState(seed); s.trees={}; s.rigid={}; s.cre=[]
        rows={c:[] for c in range(1,K)}; crn=[]
        # choose rows: every transition where something happens or an action was taken; thin out idle static ones
        act=np.array([int(((U!=41)&(U!=0)).any() or C.any()) for _,_,U,C in trs]); keep=[]
        idle=[i for i in range(len(trs)) if not act[i] and trs[i][1][0]=='noop']; busy=[i for i in range(len(trs)) if act[i] or trs[i][1][0]!='noop']
        nb_=1200; ni=300
        wb=max(1,len(busy)/nb_); wi=max(1,len(idle)/ni)
        if len(busy)>nb_: busy=list(r.choice(busy,nb_,replace=False))
        if len(idle)>ni: idle=list(r.choice(idle,ni,replace=False))
        sel=[(i,wb) for i in busy]+[(i,wi) for i in idle]
        X={c:[] for c in rows}; Y={c:[] for c in rows}; W={c:[] for c in rows}; Z={c:[] for c in rows}; rg={c:[0,0] for c in rows}
        s.F1=[]; 
        for i,w in sel:
            st,a,U,C=trs[i]; f=Feats(st,a); g=st.g; ys,xs=np.nonzero(g)
            L,m=f.lab(); sz=f.val('csz'); cols=[]
            for nm in s.names:
                v=f.val(nm); cols.append(np.full(len(ys),v,np.int16) if np.ndim(v)==0 else v[ys,xs])
            M=np.stack(cols,1) if len(ys) else np.zeros((0,len(s.names)),np.int16)
            cc=g[ys,xs]; uu=U[ys,xs]; ll=L[ys,xs]; ww=np.full(len(ys),float(w)); zz=sz[ys,xs]
            for c in np.unique(cc):
                q=cc==c; X[c].append(M[q]); Y[c].append(uu[q]); W[c].append(ww[q]); Z[c].append(zz[q])
                for l in np.unique(ll[q]):
                    u=uu[ll==l]
                    if len(u)>1 and (u!=41).any(): rg[c][0]+=1; rg[c][1]+=int((u==u[0]).all())
        D={}
        for c in rows:
            if not X[c]: continue
            x=np.concatenate(X[c]); y=np.concatenate(Y[c]); w=np.concatenate(W[c]); z=np.concatenate(Z[c]).astype(float)
            w=w/(z if rg[c][0]==0 or rg[c][1]>=.97*rg[c][0] else z**PW)
            x,inv=np.unique(np.column_stack([x,y]),axis=0,return_inverse=True); w=np.bincount(inv.ravel(),w); y=x[:,-1]; x=x[:,:-1]
            if len(y)>maxrows:
                ch=y!=41; p=np.where(ch,1.0,maxrows*.6/max(1,(~ch).sum())); p*=min(1,maxrows/p.sum()) if p.sum()>maxrows*1.3 else 1
                k=r.rand(len(y))<np.minimum(p,1); x,y,w=x[k],y[k],(w/np.minimum(p,1))[k]
            s.rigid[c]=rg[c][0]>0 and rg[c][1]>=.97*rg[c][0]; co=list(s.costs)
            if rg[c][0]:   # independent particles vs rigid bodies need different locality
                bad=('fr','adj','liq','ck','scc','selc') if s.rigid[c] else ('cfr','cadj','cib','touch','cck','csz','sel','sel1')
                co=[q+(3 if nm.split(':')[0] in bad else 0) for nm,q in zip(s.names,co)]
            s.trees[c]=Tree(s.names,s.kinds,co,s.lam).fit(x,y,w); D[c]=(x,y,w)
        # one shared rule for several colours when that is the shorter description
        s.sel_=sel; s.pool=False; ds=[c for c in D if len(s.trees[c].cls)>1]
        if len(ds)>1:
            x=np.concatenate([np.column_stack([D[c][0]]+[np.full(len(D[c][1]),int(c==k),np.int16) for k in ds]) for c in ds]); y=np.concatenate([np.where(D[c][1]==100+c,41,D[c][1]) for c in ds]); w=np.concatenate([D[c][2] for c in ds])
            # 'stay' on a cell that was just repainted with its own colour is the same event as 'become own colour'
            own=np.concatenate([np.full(len(D[c][1]),c) for c in ds]); rec=np.unique(y[y>=100])
            best=None
            for paint in (False,True):
                yy=y.copy()
                if paint:
                    ik=s.names.index('ck'); q=(x[:,ik]==1)&(y==41)&np.isin(own+100,rec); yy[q]=own[q]+100
                    if not q.any(): continue
                t=Tree(s.names+[f'SC:{k}' for k in ds],s.kinds+['b']*len(ds),s.costs+[.5]*len(ds),s.lam).fit(x,yy,w); b=t.bits()
                if best is None or b<best[0]: best=(b,t)
            s.poolbits=(best[0],sum(s.trees[c].bits() for c in ds))
            if best[0]<s.poolbits[1]:
                s.pool=True
                for c in ds: s.trees[c]=best[1]
        s.fit_creation([trs[i] for i,_ in sel],[w for _,w in sel]); s.fit_cases(trs); return s
    def ctx(s,st,a,f):
        """exact local situation of every component: 2-cell surroundings, action, click, modes"""
        L,k=f.lab(); c,H=_sig(st.g,L,k); G=st.G; l0=int(L[a[2],a[1]]) if a[0]=='click' and 0<=a[1]<st.n and 0<=a[2]<st.n else 0
        z=(a[0],G['md'],G['mv'],G['lb'],G['lr'],G['ud'])
        return L,[(l,(int(c[l]),int(H[l]),l==l0 and l0>0)+z) for l in range(1,k+1) if H[l]>=0]
    def fit_cases(s,trs):
        """one-shot memory: where the rules mispredict but the exact situation always ended the same way"""
        s.cases={}; D={}; W=set(); skip=set()
        for c,t in s.trees.items():
            if len(t.cls)==1: skip.add(c)
        for st,a,U,C in trs:
            if a[0]=='noop': continue   # autonomous events are timer driven, not situational
            f=Feats(st,a); L,K_=s.ctx(st,a,f); Q=None
            if len(K_)>25: continue
            for l,k in K_:
                if k[0] in skip: continue
                q=L==l; u=np.unique(U[q]); 
                if len(u)!=1 or u[0]==0: D.setdefault(k,set()).add(-1); continue
                D.setdefault(k,set()).add(int(u[0]))
                if Q is None: Q=s.predU(st,a)
                p=np.unique(Q[q])
                if len(p)!=1 or p[0]!=u[0]: W.add(k)
        s.cases={k:next(iter(D[k])) for k in W if len(D[k])==1 and -1 not in D[k]}
    def anchors(s,f,typ):
        """anchor cells [(y,x)] for an anchor type"""
        g=f.s.g; n=f.s.n
        if typ=='click': return [(f.a[2],f.a[1])] if f.a[0]=='click' and 0<=f.a[1]<n and 0<=f.a[2]<n else []
        if typ=='abs': return [(0,0)]
        L,m=f.lab(); c=int(typ[4:]); out=[]; seen=set()
        ys,xs=np.nonzero(g==c)
        for y,x in zip(ys,xs):
            if L[y,x] not in seen: seen.add(L[y,x]); out.append((int(y),int(x)))
        return out
    def fit_creation(s,trs,ws):
        K=s.K; FE=[]; cnt={}
        pr={'click':0,'abs':6}
        ev=[]
        for j,(st,a,U,C) in enumerate(trs):
            f=Feats(st,a); FE.append(f)
            ys,xs=np.nonzero(C)
            if len(ys)==0: continue
            for typ in ['click','abs']+[f'obj:{k}' for k in range(1,K)]:
                an=s.anchors(f,typ)
                if len(an)>12: continue
                for y,x in zip(ys,xs):
                    if st.under[y,x]==C[y,x]: continue
                    for (u,v) in an:
                        if typ!='abs' and abs(y-u)+abs(x-v)>8: continue
                        cnt.setdefault((int(C[y,x]),typ,int(x-v),int(y-u)),set()).add((j,int(y),int(x)))
        left=set().union(*cnt.values()) if cnt else set(); total=len(left)
        names=['TF']+[f'T:{k}' for k in range(1,K)]+s.names; kinds=['b']*K+s.kinds; costs=[0]*K+s.costs
        tried=0
        while left and tried<40:
            (c,typ,dx,dy),sup=max(cnt.items(),key=lambda kv:(len(kv[1]&left)*(1.0 if kv[0][1]=='click' else .9 if kv[0][1][0]=='o' else .7)-.1*(abs(kv[0][2])+abs(kv[0][3]) if kv[0][1]!='abs' else 0)))
            del cnt[(c,typ,dx,dy)]; tried+=1
            if len(sup&left)<1: break
            X=[];y=[];w=[]
            for j,f in enumerate(FE):
                for (u,v) in s.anchors(f,typ):
                    q=s.row(f,u,v,dx,dy,names)
                    if q is None: continue
                    X.append(q); y.append(int((j,u+dy,v+dx) in sup)); w.append(ws[j])
            X=np.array(X,np.int16); y=np.array(y); w=np.array(w,float)
            if y.sum()==0: continue
            t=Tree(names,kinds,costs,s.lam).fit(X,y,w)
            if len(t.cls)<2: ok=True
            else:
                li=t.apply(lambda nm:X[:,names.index(nm)],len(y)); pp=np.array([t.dist(i)[1] for i in li]); ok=(y*w*(pp>.35)).sum()>=.5*(y*w).sum() or (y*w).sum()>=3 and pp.max()>.2
            if ok:
                s.cre.append((c,typ,dx,dy,t)); left-=sup
            elif len(sup)<=1: left-=sup
            if not cnt: break
        s.unexpl=len(left)/max(1,total)
    def row(s,f,u,v,dx,dy,names):
        n=f.s.n; y=u+dy; x=v+dx
        if not(0<=y<n and 0<=x<n): return None
        k=int(f.s.g[y,x]); o=[int(k==0)]+[int(k==j) for j in range(1,s.K)]
        for nm in names[s.K:]:
            q=f.val(nm); o.append(q if np.ndim(q)==0 else int(q[u,v]))
        return o
    def step(s,st,a,rng=None):
        """rng None: most likely outcome; else sample."""
        f=Feats(st,a); g=st.g; n=st.n; U=np.zeros((n,n),np.int16); C=np.zeros((n,n),np.int8); s.lp=0.0
        for c in s.trees:
            ys,xs=np.nonzero(g==c)
            if len(ys)==0: continue
            t=s.trees[c]
            if t.nodes[0][0] is None and len(t.cls)==1: U[ys,xs]=t.cls[0]; continue
            if c in s.mix and rng is not None:
                s.wander(c,f,ys,xs,U,rng); continue
            lf=t.apply(lambda nm:(lambda v:v if np.ndim(v)==0 else v[ys,xs])(f.val(nm)),len(ys))
            P={i:t.dist(i) for i in set(lf.tolist())}
            if s.rigid.get(c):
                l=f.lab()[0][ys,xs]
                for z in np.unique(l):
                    q=np.nonzero(l==z)[0]; p=sum(P[lf[i]] for i in q)/len(q); U[ys[q],xs[q]]=t.cls[s.pick(p,rng)]
            else:
                for i in P:
                    q=np.nonzero(lf==i)[0]; p=P[i]
                    if rng is None or p.max()>.995: U[ys[q],xs[q]]=t.cls[p.argmax()]
                    else: U[ys[q],xs[q]]=t.cls[rng.choice(len(p),len(q),p=p/p.sum())]
        if s.cases and not s.mix and a[0]!='noop':
            L,K_=s.ctx(st,a,f)
            for l,k in K_:
                o=s.cases.get(k)
                if o is not None: U[L==l]=o
        for c,typ,dx,dy,t in s.cre:
            for (u,v) in s.anchors(f,typ):
                y=u+dy; x=v+dx
                if not(0<=y<n and 0<=x<n): continue
                k=int(g[y,x])
                def get(nm):
                    if nm=='TF': return int(k==0)
                    if nm.startswith('T:'): return int(k==int(nm[2:]))
                    q=f.val(nm); return q if np.ndim(q)==0 else int(q[u,v])
                i=0
                while t.nodes[i][0] is not None:
                    q=t.nodes[i][0]; v_=get(t.names[q[0]]); i=t.nodes[i][1] if (v_==q[2] if q[1]==0 else v_<=q[2]) else t.nodes[i][2]
                p=t.dist(i); p=p[list(t.cls).index(1)] if 1 in t.cls else 0
                if (p>.5 if rng is None else rng.random()<p): C[y,x]=c
        return advance(st,a,U,C)
    def wander(s,c,f,ys,xs,U,rng):
        """colour whose motion proved random in the test trajectory: uniform over the observed move set"""
        l=f.lab()[0][ys,xs]; n=f.s.n
        for z in np.unique(l):
            q=np.nonzero(l==z)[0]; D=[(u,k) for u,k in s.mix[c].items()]; D=[(u,k) for u,k in D if all(0<=ys[i]+(u-1)%9-4<n and 0<=xs[i]+(u-1)//9-4<n for i in q)] or [(41,1.)]
            p=np.array([k for _,k in D]); U[ys[q],xs[q]]=D[rng.choice(len(D),p=p/p.sum())][0]
    def adapt(s,T):
        """T: unmasked transitions of the test trajectory. If a colour's moves contradict the learned rule
        repeatedly, switch it to a symmetric random walk over the kinds of move seen."""
        s.mix={}; miss={}; seen={}; mv={}
        for st,a,U,C in T:
            p=State.copy(st); f=Feats(st,a); ys,xs=np.nonzero(st.g)
            q=s.predU(st,a)
            L=f.lab()[0]
            for l in np.unique(L[L>0]):
                y,x=np.argwhere(L==l)[0]; c=int(st.g[y,x]); u=int(U[y,x]); w=int(q[y,x])
                if u==41 and w==41: continue
                if u>=99 or w>=99: continue
                seen[c]=seen.get(c,0)+1; miss[c]=miss.get(c,0)+(u!=w); mv.setdefault(c,[]).append(u)
        for c in seen:
            if miss[c]>=2 and miss[c]>=.25*seen[c]:
                unit=[(dx+4)*9+dy+5 for dx,dy in D4]; ds=set(mv[c]); m={}
                if len(ds&set(unit))>=2: 
                    for u in unit: m[u]=1.0
                for u in mv[c]: m[u]=m.get(u,0)+(1.0 if u not in unit or len(ds&set(unit))<2 else 0)
                if 41 in ds: m[41]=mv[c].count(41)/len(mv[c])*4
                s.mix[c]=m
    def predU(s,st,a):
        f=Feats(st,a); g=st.g; U=np.zeros_like(g,dtype=np.int16)
        for c,t in s.trees.items():
            ys,xs=np.nonzero(g==c)
            if len(ys)==0: continue
            lf=t.apply(lambda nm:(lambda v:v if np.ndim(v)==0 else v[ys,xs])(f.val(nm)),len(ys)); U[ys,xs]=[t.cls[t.dist(i).argmax()] for i in lf]
        return U
    def pick(s,p,rng):
        if rng is None or p.max()>.995: return int(p.argmax())
        return int(rng.choice(len(p),p=p/p.sum()))
    def describe(s,pal):
        o=''
        for c,t in s.trees.items(): o+=f'[{pal[c]}] rigid={s.rigid[c]}\n'+t.show(f=lambda u:code(u,pal))
        for c,typ,dx,dy,t in s.cre: o+=f'CREATE {pal[c]} at {typ}+({dx},{dy})\n'+t.show(f=str)
        return o
class Memory:
    def start(s,g,K): return State(g,K,s.hid if (g==s.h0).all() else None)
    def __init__(s,bg=None): s.pal=[bg] if bg else []; s.eps=[]
    def automaton(s,E):
        """Clicks paint a colour that depends on a hidden mode; buttons/arrows move the mode.
        The painted colour reveals the mode, so transitions can be read off directly."""
        import world,collections
        A=world.AUTO; A.update(on=False,s0=-1,T={},d={}); B=world.BTN[0]; seqs=[]
        for e in E:
            q=[]
            for (_,g),(a,h) in zip(e,e[1:]):
                k,x,y=pact(a)
                if k=='click' and 0<=x<len(g) and 0<=y<len(g):
                    if B[y,x]: q.append(('e','b%d'%B[y,x]))
                    elif h[y,x]!=g[y,x] and h[y,x]: q.append(('o',int(h[y,x])))
                elif k in ARR: q.append(('e',k))
            seqs.append(q)
        s._auto(A,seqs,'auto')
        # motion-revealed mode: the colour that most often moves by itself during noops
        cnt=collections.Counter(); st0=[]
        for e in E:
            q=[]; st=State(e[0][1],len(s.pal)); pv=None
            for a,h in e[1:]:
                k,x,y=pact(a); U,C=match(st,h)
                if k=='noop':
                    L=U[(U!=41)&(U!=0)&(U<99)]; cs=st.g[(U!=41)&(U!=0)&(U<99)]
                    for c in np.unique(cs):
                        u,n=np.unique(L[cs==c],return_counts=True); cnt[int(c)]+=1; q.append(('o',int(u[n.argmax()]),int(c)))
                elif k=='click':
                    if 0<=x<len(h) and 0<=y<len(h) and B[y,x]: q.append(('e','b%d'%B[y,x]))
                else: q.append(('e',k))
                n_=State.__new__(State); n_.g=h; n_.K=st.K; n_.n=st.n; n_.vx=np.zeros_like(st.vx); n_.vy=n_.vx; st=n_
            st0.append(q)
        V=world.AUTOV; V.update(on=False,s0=-1,T={},d={},outs=[])
        if cnt:
            c=cnt.most_common(1)[0][0]; s._auto(V,[[z[:2] for z in q if z[0]=='e' or z[2]==c] for q in st0],'autov')
            if V['on']: V['outs']=sorted({n for n in V['T'].values()}|{V['s0']}-{-1}); V['on']=len(V['outs'])>1
    def _auto(s,A,seqs,nm):
        import collections
        first=collections.Counter(next((v for t,v in q if t=='o'),None) if q and [t for t,_ in q].index('o')==0 else None for q in seqs if any(t=='o' for t,_ in q))
        first.pop(None,None); outs={v for q in seqs for t,v in q if t=='o'}
        if len(outs)<2: return
        s0=first.most_common(1)[0][0] if first else -1
        for ps in range(4):
            V=collections.defaultdict(collections.Counter); ok=bad=0
            for q in seqs:
                cur=s0
                for i,(t,v) in enumerate(q):
                    if t=='o':
                        if cur is not None: ok+=cur==v; bad+=cur!=v
                        cur=v
                    else:
                        nx=q[i+1] if i+1<len(q) else None
                        if cur is not None and nx and nx[0]=='o': V[(cur,v)][nx[1]]+=1
                        cur=A['T'].get((cur,v)) if cur is not None else None
            A['T']={k:c.most_common(1)[0][0] for k,c in V.items()}
        # unseen (mode,event): generalise as 'always goes to k' or 'changes nothing', whichever fits the seen rows
        by=collections.defaultdict(list)
        for (m,e),n in A['T'].items(): by[e].append((m,n))
        for e,r in by.items():
            k,v=collections.Counter(n for _,n in r).most_common(1)[0]
            if v>sum(m==n for m,n in r) or (v==len(r) and v>1): A['d'][e]=k
        A['s0']=s0; A['on']=ok>=3 and ok>=4*bad; setattr(s,nm,(ok,bad,A['on']))
    def enc(s,g):
        for r in g:
            for c in r:
                if c not in s.pal: s.pal.append(c)
        ix={c:i for i,c in enumerate(s.pal)}; return np.array([[ix[c] for c in r] for r in g],np.int8)
    def build(s,eps,K=None):
        """eps: list of episodes [(None,g0),(a1,g1),...] in colour names"""
        E=[[(a,s.enc(g)) for a,g in e] for e in eps]; K=K or len(s.pal); T=[]; s.last=None
        import world
        world.STATIC.clear(); tot={}; ok={}
        for e in E:
            h0=e[0][1]
            for _,h in e[::5]:
                for c in np.unique(h0):
                    q=h0==c; tot[c]=tot.get(c,0)+1; ok[c]=ok.get(c,0)+((h[q]==c).mean()>.5 and (h==c).sum()<=q.sum())
        world.STATIC.update(int(c) for c in tot if c and ok[c]>=.9*tot[c])
        h0=E[0][0][1]; same=np.zeros(h0.shape); cnt=0
        for e in E:
            if (e[0][1]!=h0).any(): continue
            for _,h in e[::3]: same+=(h==h0); cnt+=1
        L,k=label(h0,True); B=np.zeros(h0.shape,np.int16); nb_=0
        for l in range(1,k+1):
            q=L==l
            if q.sum()<=6 and (same[q]>=.8*cnt).all() and nb_<9: nb_+=1; B[q]=nb_
        world.BTN[0]=B; world.BTN[1]=nb_
        cv=np.zeros((K,K),np.bool_); world.CONV[0]=cv.copy()
        for e in E:
            for (_,g),(_,h) in zip(e,e[1:]):
                q=(g!=h)&(g!=0)&(h!=0)
                if not q.any(): continue
                z=np.zeros_like(g,dtype=np.int16); U_,_c=world._match(g,h,K,z,z,world.CONV[0])
                r=U_>=100
                if r.any(): cv[g[r],U_[r]-100]=True
        world.CONV[0]=cv
        s.automaton(E)
        # what earlier episodes revealed beneath objects of the start layout
        n=E[0][0][1].shape[0]; s.hid=np.zeros((n,n),np.int8); s.h0=E[0][0][1]; seen=np.zeros((n,n),bool)
        for e in E:
            if (e[0][1]!=s.h0).any(): continue
            left=np.zeros((n,n),bool); prev=e[0][1]; bg=np.zeros((n,n),bool)
            for _,h in e[1:]:
                d=(h!=s.h0)&(s.h0!=0)&~left&~seen; left|=d
                new=d&(h!=0); s.hid[new]=h[new]; seen|=d
        for c in world.STATIC: s.hid[s.h0==c]=0
        for e in E:
            st=s.start(e[0][1],K)
            for a,h in e[1:]:
                pa=pact(a); U,C=match(st,h); T.append((st,pa,U,C)); st=advance(st,pa,U,C,h)
            s.last=st
        return T

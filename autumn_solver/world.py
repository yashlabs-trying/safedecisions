"""State tracking, transition matching and features. Everything is derived from rendered frames + own actions."""
import numpy as np, numba as nb
D4=[(-1,0),(1,0),(0,-1),(0,1)]; DN=['L','R','U','D']
D8=D4+[(-1,-1),(1,-1),(-1,1),(1,1)]; DN8=DN+['LU','RU','LD','RD']
ARR=['left','right','up','down']
def pact(a):
    if a.startswith('click'):
        p=a.split(); return ('click',int(p[1]),int(p[2]))
    return (a,-1,-1)
@nb.njit(cache=True)
def label(g,bycolor):
    """4-connected components; bycolor: same colour only, else any non-background cluster."""
    n=g.shape[0]; L=np.zeros((n,n),np.int16); k=0; st=np.empty((n*n,2),np.int16)
    for y in range(n):
        for x in range(n):
            if g[y,x]==0 or L[y,x]: continue
            k+=1; L[y,x]=k; st[0,0]=y; st[0,1]=x; s=1; c=g[y,x]
            while s:
                s-=1; a=st[s,0]; b=st[s,1]
                for dy,dx in((1,0),(-1,0),(0,1),(0,-1)):
                    u=a+dy; v=b+dx
                    if 0<=u<n and 0<=v<n and L[u,v]==0 and g[u,v]!=0 and (not bycolor or g[u,v]==c):
                        L[u,v]=k; st[s,0]=u; st[s,1]=v; s+=1
    return L,k
@nb.njit(cache=True)
def liquid(g):
    """Outcome of a standard liquid step for every cell: 0 stay 1 down 2 left 3 right."""
    n=g.shape[0]; o=np.zeros((n,n),np.int16)
    for y in range(n-1):
        for x in range(n):
            if g[y,x]==0: continue
            if g[y+1,x]==0: o[y,x]=1; continue
            best=10**6; bx=-1
            for h in range(n):
                if g[y+1,h]==0 and g[y,h]==0:
                    d=(h-x)*(h-x)
                    if d<=best: best=d; bx=h
            if bx>=0:
                s=1 if bx>x else -1
                if 0<=x+s<n and g[y,x+s]==0: o[y,x]=3 if s>0 else 2
    return o
@nb.njit(cache=True)
def compfree(g,L,k,dx,dy,mode):
    """Per component: can it shift by (dx,dy)? mode 0: inside grid & free; 1: inside grid only."""
    n=g.shape[0]; ok=np.ones(k+1,np.int16)
    for y in range(n):
        for x in range(n):
            l=L[y,x]
            if l==0: continue
            u=y+dy; v=x+dx
            if not(0<=u<n and 0<=v<n): ok[l]=0
            elif mode==0 and g[u,v]!=0 and L[u,v]!=l: ok[l]=0
    o=np.zeros((n,n),np.int16)
    for y in range(n):
        for x in range(n):
            if L[y,x]: o[y,x]=ok[L[y,x]]
    return o
@nb.njit(cache=True)
def compadj(g,L,k,dx,dy,c):
    n=g.shape[0]; ok=np.zeros(k+1,np.int16)
    for y in range(n):
        for x in range(n):
            l=L[y,x]
            if l==0: continue
            u=y+dy; v=x+dx
            if 0<=u<n and 0<=v<n and g[u,v]==c and L[u,v]!=l: ok[l]=1
    o=np.zeros((n,n),np.int16)
    for y in range(n):
        for x in range(n):
            if L[y,x]: o[y,x]=ok[L[y,x]]
    return o
@nb.njit(cache=True)
def nearest(g,c):
    """dx,dy to nearest cell of colour c (99 when none)."""
    n=g.shape[0]; X=np.full((n,n),99,np.int16); Y=np.full((n,n),99,np.int16)
    P=[(y,x) for y in range(n) for x in range(n) if g[y,x]==c]
    for y in range(n):
        for x in range(n):
            if g[y,x]==0 and c!=0: 
                pass
            b=10**6
            for (u,v) in P:
                if u==y and v==x: continue
                d=abs(u-y)+abs(v-x)
                if d<b: b=d; X[y,x]=v-x; Y[y,x]=u-y
    return X,Y
def shift(a,dx,dy,fill):
    """value of neighbour at +(dx,dy)"""
    n=a.shape[0]; o=np.full_like(a,fill)
    ys=slice(max(0,-dy),min(n,n-dy)); xs=slice(max(0,-dx),min(n,n-dx))
    yt=slice(max(0,dy),min(n,n+dy)); xt=slice(max(0,dx),min(n,n+dx))
    o[ys,xs]=a[yt,xt]; return o
CAP=200
BTN=[None,0]   # map cell->button id (small components of the start layout that never change), count
AUTO=dict(on=False,s0=-1,T={},d={})   # learned latent paint-mode automaton
AUTOV=dict(on=False,s0=-1,T={},d={},outs=[])   # same, mode revealed by the direction of self-motion
def auto_next(m,e,A=None):
    A=A or AUTO
    if not A['on']: return m
    return A['T'].get((m,e),A['d'].get(e,m))
STATIC=set()   # colours never seen to move or change (candidate buttons)
class State:
    __slots__=('g','n','age','scl','srec','vx','vy','under','t','G','K','acc','scc','acl','lvx','lvy')
    def __init__(s,g,K,under=None):
        s.acc=np.zeros((K,)+g.shape,np.int16); s.acl=s.acc.copy()
        s.g=g; n=s.n=g.shape[0]; z=lambda v:np.full((n,n),v,np.int16)
        s.age=z(0); s.scl=z(CAP); s.srec=z(CAP); s.scc=z(CAP); s.lvx=z(0); s.lvy=z(0); s.vx=z(0); s.vy=z(0); s.under=np.zeros((n,n),np.int8) if under is None else under.copy(); s.t=0; s.K=K
        s.G=dict(la=-1,lc=-1,pa=0,lr=0,ud=0,sna=CAP,sck=CAP,par=(0,)*K,nc=(0,)*K,pc=-1,ln=-1,ls=-1,md=AUTO['s0'],mv=AUTOV['s0'],lb=0,bt=(-1,)*10)
    def copy(s):
        o=State.__new__(State); o.n=s.n;o.t=s.t;o.K=s.K;o.G=s.G
        for f in('g','age','scl','srec','vx','vy','under','acc','scc','acl','lvx','lvy'): setattr(o,f,getattr(s,f).copy())
        return o
@nb.njit(cache=True)
def _match(g,h,K,pvx,pvy,conv):
    """Explain frame h from g. U[y,x]=update code per non-bg cell; C = cells of h left unexplained (created).
    codes: 1..81 move (41 stay), 99 vanish, 100+c recolour, 1000+100c+m move m and recolour to c"""
    n=g.shape[0]; U=np.zeros((n,n),np.int16); claim=np.zeros((n,n),np.int8); done=np.zeros((n,n),np.int8)
    L,k=label(g,True)
    DS=[(0,0)]
    for r in range(1,5):
        for dx in range(-r,r+1):
            for dy in range(-r,r+1):
                if abs(dx)+abs(dy)==r: DS.append((dx,dy))
    cells=[[(0,0)] for _ in range(k+1)]
    for y in range(n):
        for x in range(n):
            if L[y,x]: cells[L[y,x]].append((y,x))
    for ph in range(3):
      if ph==1:
        # per-cell explanations for what rigid motion did not cover
        for y in range(n):
            for x in range(n):
                if g[y,x] and not done[y,x] and h[y,x]==g[y,x] and not claim[y,x]:
                    done[y,x]=1; claim[y,x]=1; U[y,x]=41
        for (dx,dy) in DS[1:5]+[(-1,-1),(1,-1),(-1,1),(1,1)]:
            for y in range(n):
                for x in range(n):
                    if g[y,x] and not done[y,x]:
                        u=y+dy; v=x+dx
                        if 0<=u<n and 0<=v<n and h[u,v]==g[y,x] and not claim[u,v]:
                            done[y,x]=1; claim[u,v]=1; U[y,x]=(dx+4)*9+(dy+4)+1
        for (dx,dy) in [(0,1),(0,-1),(-1,0),(1,0),(-1,1),(1,1),(-1,-1),(1,-1)]:
            for y in range(n):
                for x in range(n):
                    if g[y,x] and not done[y,x] and h[y,x]!=g[y,x]:
                        u=y+dy; v=x+dx
                        if 0<=u<n and 0<=v<n and h[u,v]!=0 and not claim[u,v] and h[u,v]!=g[u,v] and conv[g[y,x],h[u,v]]:
                            done[y,x]=1; claim[u,v]=1; U[y,x]=1000+100*h[u,v]+(dx+4)*9+(dy+4)+1
        for (dx,dy) in [(0,-2),(0,2),(-2,0),(2,0)]:
            for y in range(n):
                for x in range(n):
                    if g[y,x] and not done[y,x]:
                        u=y+dy; v=x+dx
                        if 0<=u<n and 0<=v<n and h[u,v]==g[y,x] and not claim[u,v]:
                            done[y,x]=1; claim[u,v]=1; U[y,x]=(dx+4)*9+(dy+4)+1
        continue
      for (dx,dy) in DS:
        near=abs(dx)<=1 and abs(dy)<=1
        for l in range(1,k+1):
            cl=cells[l]
            if done[cl[1][0],cl[1][1]]: continue
            if ph==0 and len(cl)==2 and not near: continue
            if ph==2 and len(cl)!=2: continue
            c=g[cl[1][0],cl[1][1]]; ok=True; inside=0
            for i in range(1,len(cl)):
                u=cl[i][0]+dy; v=cl[i][1]+dx
                if 0<=u<n and 0<=v<n:
                    inside+=1
                    if h[u,v]!=c or claim[u,v]==1: ok=False; break
            if not ok or inside==0: continue
            if inside<len(cl)-1:
                if inside*2<len(cl)-1: continue
                y0,x0=cl[1]
                if not(pvx[y0,x0]==dx and pvy[y0,x0]==dy):      # 'shrank in place' explains it equally well
                    stay=0
                    for i in range(1,len(cl)): stay+=h[cl[i][0],cl[i][1]]==c
                    if stay>=inside: continue
            for i in range(1,len(cl)):
                y,x=cl[i]; u=y+dy; v=x+dx; done[y,x]=1
                U[y,x]=(dx+4)*9+(dy+4)+1
                if 0<=u<n and 0<=v<n: claim[u,v]=1
    cov=claim.copy()
    for y in range(n):
        for x in range(n):
            if g[y,x] and not done[y,x]:
                if cov[y,x]: U[y,x]=41          # covered by a mover -> still there underneath
                elif h[y,x]!=0: U[y,x]=100+h[y,x]; claim[y,x]=1
                else: U[y,x]=99                 # vanished
    C=np.zeros((n,n),np.int8)
    for y in range(n):
        for x in range(n):
            if h[y,x]!=0 and not claim[y,x]: C[y,x]=h[y,x]
    return U,C
CONV=[None]   # colour pairs seen to turn into each other in place
def match(s,h):
    c=CONV[0]
    if c is None or c.shape[0]<s.K: c=np.zeros((s.K,s.K),np.bool_)
    return _match(s.g,h,s.K,s.vx,s.vy,c)
@nb.njit(cache=True)
def _apply(g,age,scl,srec,vx,vy,under,U,C,ckx,cky):
    n=g.shape[0]; z=lambda: np.zeros((n,n),np.int16)
    G=np.zeros((n,n),np.int8); A=z(); S=np.full((n,n),200,np.int16); R=np.full((n,n),200,np.int16); X=z(); Y=z(); un=np.zeros((n,n),np.int8)
    if ckx>=0 and 0<=cky<n and 0<=ckx<n: 
        L,k=label(g,True); l=L[cky,ckx]
    else:
        L=np.zeros((n,n),np.int16); l=0
    for ph in range(2):   # stayers first, movers drawn on top
        for y in range(n):
            for x in range(n):
                if g[y,x]==0: continue
                u=U[y,x]
                if u==0: u=41
                if u==99: 
                    if ph==0 and under[y,x] and G[y,x]==0: G[y,x]=under[y,x]
                    continue
                if u>=1000: c=np.int8((u-1000)//100); m_=(u-1000)%100; dx=(m_-1)//9-4; dy=(m_-1)%9-4; mv=True
                elif u>=100: mv=False; dx=0; dy=0; c=np.int8(u-100)
                else: dx=(u-1)//9-4; dy=(u-1)%9-4; mv=(dx!=0 or dy!=0); c=g[y,x]
                if mv!=(ph==1): continue
                a=y+dy; b=x+dx
                if mv and under[y,x] and G[y,x]==0: G[y,x]=under[y,x]; S[y,x]=200; R[y,x]=200
                if not(0<=a<n and 0<=b<n): continue
                if not mv: un[a,b]=under[y,x]
                elif G[a,b]!=0 and G[a,b]!=c: un[a,b]=G[a,b]
                G[a,b]=c; A[a,b]=min(200,age[y,x]+1)
                S[a,b]=0 if (l and L[y,x]==l) else min(200,scl[y,x]+1)
                R[a,b]=0 if u>=100 else min(200,srec[y,x]+1); X[a,b]=dx; Y[a,b]=dy
    for y in range(n):
        for x in range(n):
            if C[y,x]:
                if G[y,x] and G[y,x]!=C[y,x]: un[y,x]=G[y,x]
                G[y,x]=C[y,x]; A[y,x]=0; S[y,x]=200; R[y,x]=200; X[y,x]=0; Y[y,x]=0
    return G,A,S,R,X,Y,un
@nb.njit(cache=True)
def _acc(acc,g,h,vx,vy,srec,age,scl,ckr):
    K,n,_=acc.shape; pres=np.zeros(K,np.int16); o=np.zeros_like(acc)
    for y in range(n):
        for x in range(n): pres[g[y,x]]=1
    for y in range(n):
        for x in range(n):
            if h[y,x]==0 or srec[y,x]==0 or age[y,x]==0 or (ckr and scl[y,x]==0): continue
            a=y-vy[y,x]; b=x-vx[y,x]
            if not(0<=a<n and 0<=b<n): continue
            for k in range(1,K): o[k,y,x]=min(200,acc[k,a,b]+pres[k])
    return o
@nb.njit(cache=True)
def _lv(lx,ly,h,vx,vy,age):
    """last non-zero displacement, carried along"""
    n=h.shape[0]; X=np.zeros((n,n),np.int16); Y=np.zeros((n,n),np.int16)
    for y in range(n):
        for x in range(n):
            if h[y,x]==0 or age[y,x]==0: continue
            if vx[y,x] or vy[y,x]: X[y,x]=vx[y,x]; Y[y,x]=vy[y,x]
            else: X[y,x]=lx[y,x]; Y[y,x]=ly[y,x]
    return X,Y
@nb.njit(cache=True)
def _scc(scc,g,h,vx,vy,age,cx,cy):
    n=g.shape[0]; o=np.full((n,n),200,np.int16)
    for y in range(n):
        for x in range(n):
            if h[y,x]==0 or age[y,x]==0: continue
            a=y-vy[y,x]; b=x-vx[y,x]
            if not(0<=a<n and 0<=b<n): continue
            o[y,x]=0 if (a==cy and b==cx) else min(200,scc[a,b]+1)
    return o
def advance(s,a,U,C,force=None):
    k,x,y=a; o=State.__new__(State); o.n=s.n; o.K=s.K; o.t=s.t+1
    o.g,o.age,o.scl,o.srec,o.vx,o.vy,o.under=_apply(s.g,s.age,s.scl,s.srec,s.vx,s.vy,s.under,U,C,x if k=='click' else -1,y)
    if force is not None:
        bad=o.g!=force
        if bad.any(): o.g=np.where(bad,force,o.g); o.under[bad]=0
    o.acc=_acc(s.acc,s.g,o.g,o.vx,o.vy,o.srec,o.age,o.scl,False); o.acl=_acc(s.acl,s.g,o.g,o.vx,o.vy,o.srec,o.age,o.scl,True)
    o.lvx,o.lvy=_lv(s.lvx,s.lvy,o.g,o.vx,o.vy,o.age)
    o.scc=_scc(s.scc,s.g,o.g,o.vx,o.vy,o.age,x if k=='click' else -1,y)
    G=dict(s.G); G['sna']=min(CAP,G['sna']+1); G['sck']=min(CAP,G['sck']+1)
    if k!='noop':
        G['sna']=0
        if k=='click':
            c=int(s.g[y,x]) if 0<=x<s.n and 0<=y<s.n else 0
            G['pc']=G['lc'] if G['lc']!=c else G['pc']; G['lc']=c; G['pa']^=1; G['sck']=0
            if c: G['ln']=c
            b=int(BTN[0][y,x]) if BTN[0] is not None and BTN[0].shape==s.g.shape and 0<=x<s.n and 0<=y<s.n else 0
            if b: G['lb']=b; G['md']=auto_next(G['md'],'b%d'%b); G['mv']=auto_next(G['mv'],'b%d'%b,AUTOV); bt=list(G['bt']); bt[b]=s.t; G['bt']=tuple(bt)
            if c in STATIC: G['ls']=c
            p=list(G['par']); p[c]^=1; G['par']=tuple(p); q=list(G['nc']); q[c]=min(30,q[c]+1); G['nc']=tuple(q)
        else:
            i=ARR.index(k); G['la']=i; G['md']=auto_next(G['md'],k); G['mv']=auto_next(G['mv'],k,AUTOV)
            if i<2: G['lr']=max(-1,min(1,G['lr']+(1 if i else -1)))
            else: G['ud']=max(-1,min(1,G['ud']+(1 if i==3 else -1)))
    o.G=G; return o
class Feats:
    """Lazy feature access for one (state, action). val(name) -> int or (n,n) int16 array."""
    def __init__(s,st,a): s.s=st; s.a=a; s.c={}
    def lab(s):
        if 'L' not in s.c: s.c['L']=label(s.s.g,True)
        return s.c['L']
    def val(s,f):
        v=s.c.get(f)
        if v is None: v=s.c[f]=s.calc(f)
        return v
    def calc(s,f):
        st=s.s; g=st.g; G=st.G; k,x,y=s.a; p=f.split(':'); h=p[0]; n=st.n
        ck=(k=='click')
        if h=='A': return int(k==p[1])
        if h=='CC': return int(ck and 0<=x<n and 0<=y<n and g[y,x]==int(p[1]))
        if h=='t': return st.t
        if h=='tm': return st.t%int(p[1])
        if h=='la': return int(G['la']==int(p[1]))
        if h=='lc': return int(G['lc']==int(p[1]))
        if h=='ln': return int(G['ln']==int(p[1]))
        if h=='ls': return int(G['ls']==int(p[1]))
        if h=='mv': return int(G['mv']==int(p[1]))
        if h=='md': return int(G['md']==int(p[1]))
        if h=='lb': return int(G['lb']==int(p[1]))
        if h=='rb': return int(G['bt'][int(p[1])]>G['bt'][int(p[2])])
        if h=='CB': return int(ck and BTN[0] is not None and 0<=x<n and 0<=y<n and BTN[0][y,x]==int(p[1]))
        if h=='pa': return G['pa']
        if h in('lr','ud','sna','sck'): return G[h]
        if h=='par': return G['par'][int(p[1])]
        if h=='nc': return G['nc'][int(p[1])]
        if h=='n': return int((g==int(p[1])).sum())
        if h=='fr': dx,dy=D8[int(p[1])]; return (shift(g,dx,dy,99)==0).astype(np.int16)
        if h=='adj': dx,dy=D8[int(p[1])]; return (shift(g,dx,dy,99)==int(p[2])).astype(np.int16)
        if h=='cfr': dx,dy=D4[int(p[1])]; L,m=s.lab(); return compfree(g,L,m,dx,dy,0)
        if h=='cib': dx,dy=D4[int(p[1])]; L,m=s.lab(); return compfree(g,L,m,dx,dy,1)
        if h=='cadj': dx,dy=D4[int(p[1])]; L,m=s.lab(); return compadj(g,L,m,dx,dy,int(p[2]))
        if h=='touch': return np.maximum.reduce([s.val(f'cadj:{i}:{p[1]}') for i in range(4)])
        if h in('ndx','ndy','nds','nsx','nsy'):
            key='near:'+p[1]
            if key not in s.c: s.c[key]=nearest(g,int(p[1]))
            X,Y=s.c[key]
            if h=='ndx': return np.clip(X,-5,5)*(X!=99)+9*(X==99)
            if h=='ndy': return np.clip(Y,-5,5)*(Y!=99)+9*(Y==99)
            return np.minimum(12,abs(X)+abs(Y))
        if h=='rel': a_=s.val('ndx:'+p[1]); b_=s.val('ndy:'+p[1]); return np.where((abs(a_)<5)&(abs(b_)<5),(a_+9)*20+b_+9,0).astype(np.int16)
        if h in('ck','cck','ccl'):
            o=np.zeros((n,n),np.int16)
            if ck and 0<=x<n and 0<=y<n:
                if h=='ck': o[y,x]=1
                else:
                    L=s.lab()[0] if h=='cck' else label(g,False)[0]
                    if L[y,x]: o=(L==L[y,x]).astype(np.int16)
            return o
        if h in('age','scl','scc','srec','vx','vy','lvx','lvy'): return getattr(st,h)
        if h=='acc': return st.acc[int(p[1])]
        if h=='acl': return st.acl[int(p[1])]
        if h=='sel': m=st.scl.min(); return ((st.scl==m)&(st.scl<CAP)&(g!=0)).astype(np.int16)
        if h=='selc': m=st.scc.min(); return ((st.scc==m)&(st.scc<CAP)&(g!=0)).astype(np.int16)
        if h=='sel1': return ((st.scl==G['sck'])&(st.scl<CAP)&(g!=0)).astype(np.int16)
        if h=='SC': return (g==int(p[1])).astype(np.int16)
        if h=='ecl': return (st.scc<CAP).astype(np.int16)
        if h=='ecc': return (st.scl<CAP).astype(np.int16)
        if h=='un': return (st.under==int(p[1])).astype(np.int16)
        if h=='x': return np.tile(np.arange(n,dtype=np.int16),(n,1))
        if h=='y': return np.tile(np.arange(n,dtype=np.int16)[:,None],(1,n))
        if h=='csz':
            L,m=s.lab(); return np.bincount(L.ravel(),minlength=m+1).astype(np.int16)[L]
        if h=='liq': return (s.val('_liq')==int(p[1])).astype(np.int16)
        if h=='_liq': return liquid(g)
        if h=='kx': return np.clip(x-s.val('x'),-9,9) if ck else np.full((n,n),50,np.int16)
        if h=='ky': return np.clip(y-s.val('y'),-9,9) if ck else np.full((n,n),50,np.int16)
        raise KeyError(f)
def featlist(K):
    """(name, kind, cost in bits). kind b: boolean; e: ==v ; n: <=v and ==v"""
    F=[(f'A:{a}','b',0) for a in ARR+['click','noop']]
    F+=[(f'CC:{c}','b',0) for c in range(K)]
    F+=[('ck','b',0),('cck','b',0),('ccl','b',.5)]
    F+=[(f'fr:{i}','b',0 if i<4 else 1) for i in range(8)]+[(f'cfr:{i}','b',0) for i in range(4)]+[(f'cib:{i}','b',.2) for i in range(4)]
    F+=[(f'adj:{i}:{c}','b',1) for i in range(8) for c in range(1,K)]+[(f'cadj:{i}:{c}','b',.5) for i in range(4) for c in range(1,K)]
    F+=[(f'touch:{c}','b',.3) for c in range(1,K)]
    for c in range(1,K): F+=[(f'ndx:{c}','n',2),(f'ndy:{c}','n',2),(f'nds:{c}','n',2)]
    F+=[(f'liq:{i}','b',.3) for i in range(4)]
    F+=[(f'la:{i}','b',1) for i in range(-1,4)]+[(f'lc:{c}','b',1) for c in range(K)]+[(f'ln:{c}','b',1) for c in [-1]+list(range(1,K))]+[(f'ls:{c}','b',.5) for c in [-1]+list(range(1,K))]+[('lr','e',.7),('ud','e',.7),('pa','b',1.5)]
    F+=[(f'par:{c}','b',1.5) for c in range(K)]+[(f'nc:{c}','n',3) for c in range(K)]+[(f'n:{c}','n',3) for c in range(1,K)]
    F+=[('vx','e',.5),('vy','e',.5),('lvx','e',.7),('lvy','e',.7),('age','n',2),('scl','n',2),('scc','n',1.5),('srec','n',2),('sna','n',3),('sck','n',3)]
    F+=[(f'tm:{k}','e',2) for k in range(2,11)]+[('t','n',4),('x','n',3),('y','n',3),('csz','n',2)]
    F+=[(f'un:{c}','b',1) for c in range(1,K)]+[(f'rel:{c}','e',2.5) for c in range(1,K)]+[(f'acc:{c}','n',2.5) for c in range(1,K)]
    F+=[(f'acl:{c}','n',2) for c in range(1,K)]+[('ecl','b',.3),('ecc','b',.5),('sel','b',.3),('sel1','b',.3),('selc','b',.3)]
    if AUTO['on']:   # a verified mode automaton replaces its cruder proxies
        F=[(n,k,c+(1.5 if n.split(':')[0] in('la','lc','ln','ls','lr','ud','nc','par','t') else 0)) for n,k,c in F]+[(f'md:{c}','b',.2) for c in range(1,K)]
    if AUTOV['on']: F+=[(f'mv:{u}','b',1.2) for u in AUTOV['outs']]
    nb_=BTN[1]; F+=[(f'lb:{i}','b',.3) for i in range(nb_+1)]+[(f'CB:{i}','b',.3) for i in range(1,nb_+1)]+[(f'rb:{i}:{j}','b',1) for i in range(1,nb_+1) for j in range(1,nb_+1) if i!=j]
    return F

@nb.njit(cache=True)
def _sig(g,L,k):
    """hash of the 2-cell surroundings of every component"""
    n=g.shape[0]; x0=np.full(k+1,99); y0=np.full(k+1,99); x1=np.full(k+1,-1); y1=np.full(k+1,-1); c=np.zeros(k+1,np.int64); H=np.zeros(k+1,np.int64)
    for y in range(n):
        for x in range(n):
            l=L[y,x]
            if l: x0[l]=min(x0[l],x); x1[l]=max(x1[l],x); y0[l]=min(y0[l],y); y1[l]=max(y1[l],y); c[l]=g[y,x]
    for l in range(1,k+1):
        h=np.int64(7)
        if (x1[l]-x0[l]+1)*(y1[l]-y0[l]+1)>36: H[l]=-1; continue
        for y in range(y0[l]-2,y1[l]+3):
            for x in range(x0[l]-2,x1[l]+3):
                v=50 if not(0<=y<n and 0<=x<n) else (49 if L[y,x]==l else g[y,x])
                h=(h*np.int64(1000003)+v+1)&np.int64(0x3FFFFFFFFFFFFFFF)
        H[l]=h
    return c,H
def _L5(g,L,k,stat):
    c,H=_sig(g,L,k)
    return [(int(c[l]),int(H[l])) for l in range(1,k+1) if H[l]>=0 and not stat[c[l]]]

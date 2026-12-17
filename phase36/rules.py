"""Phase 36 expanded discovery fitters (generic array/boolean/counter compositions)."""
from __future__ import annotations
from itertools import permutations
from math import log2
import time
import numpy as np
from phase28 import search as S28
from phase32.discovery import evaluate_model
from phase32.compose import PERMS
PERM_ARRAY=np.array(PERMS,dtype=np.uint8)
_G={}
def make_step(desc):
    t=desc[0]
    if t=='gated_ctr':
        _,perm,n,k,b,ih=desc
        def step(mem,a):
            c=mem; r=perm[a]
            if r==0: c=(c+1)%n
            elif r==1: c=(c+b)%n
            elif r==2: c=0
            return c,(1 if (r==3 and c<k) else 0)
    elif t=='affine_ctr':
        _,perm,n,k,M,C,ih=desc
        def step(mem,a):
            h=mem; r=perm[a]
            if r==0: h=(M*h+C)%n
            elif r==1: h=(h-2)%n
            elif r==2: h=0
            else: h=(h+3)%n
            return h,(1 if h<k else 0)
    elif t=='periodic_ctr':
        _,perm,K,B,C,istart,ireset=desc
        def step(mem,a):
            x,h=mem; r=perm[a]
            if r==0:
                h=(h+1)%K; x=B if h==0 else x+C
            elif r==1: x=ireset
            elif r==2: x=0
            return (x,h),x
    else: raise ValueError(t)
    return step
def make_candidate(desc):
    t=desc[0]
    if t=='gated_ctr': mem=desc[5]
    elif t=='affine_ctr': mem=desc[6]
    elif t=='periodic_ctr': mem=(desc[5],0)
    return (mem,make_step(desc),desc)
def complexity36(d):
    if not isinstance(d,(tuple,list)) or not d: return 999
    t=d[0]
    if t=='gated_ctr': return 10+int(log2(d[2]))+int(log2(d[3]))+(d[4]>1)
    if t=='affine_ctr': return 12+int(log2(d[2]))+int(log2(d[3]))+(d[4]>2)+(d[5]>1)
    if t=='periodic_ctr': return 11+int(log2(d[2]))+(d[3]>1)+(d[4]>1)+int(log2(d[5]+1))
    from phase32.discovery import complexity as c34
    return c34(d)
def _grid(schema):
    if schema in _G: return _G[schema]
    cols=[]
    for pidx in range(len(PERMS)):
        if schema=='gated_ctr':
            for n in range(9,37):
                K,B,I=np.meshgrid(np.arange(1,9,dtype=np.uint16),np.arange(1,5,dtype=np.uint16),np.arange(0,n,dtype=np.uint16),indexing='ij')
                K=K.ravel();B=B.ravel();I=I.ravel();cols.append((np.full(len(K),pidx,dtype=np.uint16),np.full(len(K),n,dtype=np.uint16),K,B,I))
        elif schema=='affine_ctr':
            for n in range(9,37):
                K,M,C,I=np.meshgrid(np.arange(1,9,dtype=np.uint16),np.array([2,3],dtype=np.uint16),np.arange(1,5,dtype=np.uint16),np.arange(0,n,dtype=np.uint16),indexing='ij')
                K=K.ravel();M=M.ravel();C=C.ravel();I=I.ravel();cols.append((np.full(len(K),pidx,dtype=np.uint16),np.full(len(K),n,dtype=np.uint16),K,M,C,I))
        else:
            K,B,C,IS,IR=np.meshgrid(np.arange(2,9,dtype=np.uint16),np.arange(1,5,dtype=np.uint16),np.arange(1,5,dtype=np.uint16),np.arange(0,9,dtype=np.uint16),np.arange(0,9,dtype=np.uint16),indexing='ij')
            K=K.ravel();B=B.ravel();C=C.ravel();IS=IS.ravel();IR=IR.ravel();cols.append((np.full(len(K),pidx,dtype=np.uint16),K,B,C,IS,IR))
    arr=tuple(np.concatenate([c[j] for c in cols]) for j in range(len(cols[0])))
    _G[schema]=arr; return arr

def fit_schema(tree,schema,max_survivors=20000,chunk=50000):
    edges=tree.edges; node_count=len(edges)+1; arr=_grid(schema); total=len(arr[0]); stats={'schema':schema,'searched':int(total),'matches':0,'truncated':False,'elapsed_s':0}; t0=time.time(); res=[]
    for start in range(0,total,chunk):
        end=min(total,start+chunk); B=end-start
        pidx=arr[0][start:end].copy(); roles=PERM_ARRAY[pidx].copy()
        if schema=='gated_ctr':
            n_a=arr[1][start:end]; k_a=arr[2][start:end]; b_a=arr[3][start:end]; i_a=arr[4][start:end]
            state=np.zeros((B,node_count),dtype=np.uint16); state[:,0]=i_a
        elif schema=='affine_ctr':
            n_a=arr[1][start:end]; k_a=arr[2][start:end]; M_a=arr[3][start:end]; C_a=arr[4][start:end]; i_a=arr[5][start:end]
            state=np.zeros((B,node_count),dtype=np.uint16); state[:,0]=i_a
        else:
            K_a=arr[1][start:end]; B_a=arr[2][start:end]; C_a=arr[3][start:end]; IS_a=arr[4][start:end]; IR_a=arr[5][start:end]
            x=np.zeros((B,node_count),dtype=np.int32); h=np.zeros((B,node_count),dtype=np.uint8); x[:,0]=IS_a
        for ei,(p,u,yobs) in enumerate(edges,1):
            rows=state.shape[0] if schema!='periodic_ctr' else x.shape[0]
            if rows==0: break
            role=roles[:,u]
            if schema=='gated_ctr':
                c=state[:,p].copy().astype(np.int32); na=n_a.astype(np.int32); ba=b_a.astype(np.int32); ka=k_a.astype(np.int32)
                c=np.where(role==0,(c+1)%na,np.where(role==1,(c+ba)%na,np.where(role==2,0,c))).astype(np.uint16)
                out=np.where(role==3,(c<ka).astype(np.uint8),0).astype(np.uint8)
            elif schema=='affine_ctr':
                h0=state[:,p].copy().astype(np.int32); na=n_a.astype(np.int32); ka=k_a.astype(np.int32); Ma=M_a.astype(np.int32); Ca=C_a.astype(np.int32)
                h1=np.where(role==0,(Ma*h0+Ca)%na,np.where(role==1,(h0-2)%na,np.where(role==2,0,(h0+3)%na)))
                c=h1.astype(np.uint16); out=(c<ka).astype(np.uint8)
            else:
                xx=x[:,p].copy(); hh=h[:,p].copy(); role=roles[:,u]
                ka=K_a.astype(np.int32); ba=B_a.astype(np.int32); ca=C_a.astype(np.int32); ira=IR_a.astype(np.int32)
                h2=(hh+1)%ka
                x2=np.where(role==0,np.where(h2==0,ba,xx+ca),np.where(role==1,ira,np.where(role==2,0,xx))).astype(np.int32)
                h2=np.where(role==0,h2,hh).astype(np.uint8)
                out=x2.astype(np.uint8) # only low bits compared; values may >255 but targets small; compare int below
                # override compare on full int
            if schema=='periodic_ctr':
                keep=(x2==yobs)
            else:
                keep=(out==yobs)
            if not np.any(keep):
                if schema=='periodic_ctr': x=x[:0];h=h[:0]
                else: state=state[:0]
                break
            # filter all arrays
            roles=roles[keep]; pidx=pidx[keep]
            if schema=='gated_ctr':
                n_a=n_a[keep];k_a=k_a[keep];b_a=b_a[keep];i_a=i_a[keep];state=state[keep];state[:,ei]=c[keep]
            elif schema=='affine_ctr':
                n_a=n_a[keep];k_a=k_a[keep];M_a=M_a[keep];C_a=C_a[keep];i_a=i_a[keep];state=state[keep];state[:,ei]=c[keep]
            else:
                K_a=K_a[keep];B_a=B_a[keep];C_a=C_a[keep];IS_a=IS_a[keep];IR_a=IR_a[keep];x=x[keep];h=h[keep];x[:,ei]=x2[keep];h[:,ei]=h2[keep]
        rows=state.shape[0] if schema!='periodic_ctr' else x.shape[0]
        if rows:
            stats['matches']+=int(rows)
            for j in range(rows):
                if len(res)>=max_survivors: stats['truncated']=True; continue
                perm=PERMS[int(pidx[j])]
                if schema=='gated_ctr': d=('gated_ctr',perm,int(n_a[j]),int(k_a[j]),int(b_a[j]),int(i_a[j]))
                elif schema=='affine_ctr': d=('affine_ctr',perm,int(n_a[j]),int(k_a[j]),int(M_a[j]),int(C_a[j]),int(i_a[j]))
                else: d=('periodic_ctr',perm,int(K_a[j]),int(B_a[j]),int(C_a[j]),int(IS_a[j]),int(IR_a[j]))
                res.append(make_candidate(d))
    stats['survivors']=len(res); stats['elapsed_s']=round(time.time()-t0,3); return res,stats

def fit_improved_expr(tree,max_keep=2000):
    t0=time.time(); stats={'searched':'expression_synth_unconditional','elapsed_s':0}
    try:
        models=S28._expressions(tree)
        checked=S28._checked(models,tree)
    except Exception as exc:
        stats['error']=type(exc).__name__; checked=[]
    out=[m for m,_ in checked[:max_keep]]
    stats.update({'models':len(checked),'retained':len(out),'truncated':len(checked)>max_keep,'elapsed_s':round(time.time()-t0,3)})
    return out,stats

def build_pool36(tree,*,use_expr=True,use_new=True):
    """Injected candidate pool builder: frozen Phase34 pool + unconditional existing expression search + new schemas."""
    from phase32.discovery import build_pool as base_build
    t0=time.time(); base_pool,base_stats=base_build(tree); bydesc={repr(m[2]):(m,s) for m,s in base_pool}; extra_stats={'expr':None,'schemas':{},'extra_retained':0,'extra_pruned':0,'elapsed_s':0}
    if use_expr:
        models,st=fit_improved_expr(tree); extra_stats['expr']=st
        for m in models:
            states=evaluate_model(m,tree)
            if states is not None: bydesc.setdefault(repr(m[2]),(m,states))
            else: extra_stats['extra_pruned']+=1
    if use_new:
        for schema in ('gated_ctr','affine_ctr','periodic_ctr'):
            models,st=fit_schema(tree,schema); extra_stats['schemas'][schema]=st
            for m in models:
                states=evaluate_model(m,tree)
                if states is not None: bydesc.setdefault(repr(m[2]),(m,states))
                else: extra_stats['extra_pruned']+=1
    items=list(bydesc.values()); items.sort(key=lambda ms:(complexity36(ms[0][2]),repr(ms[0][2])))
    stats={**base_stats,'phase36_extra':extra_stats,'pool_size':len(items),'extra_retained':sum(1 for k in bydesc if k in {repr(m[2]) for m in models}) if use_expr else 0,'pool_build_elapsed_s':round(time.time()-t0,4)}
    extra_stats['extra_retained']=len(items)-len(base_pool); stats['extra_retained']=extra_stats['extra_retained']; stats['elapsed_s']=stats['pool_build_elapsed_s']
    return items,stats

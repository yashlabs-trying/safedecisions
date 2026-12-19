import sys,pickle,time; from split import DEV,HOLD; import harness; from learn import *
def load(w,k,s): return pickle.load(open(f'/tmp/cache_{w}_{k}_{s}.pkl','rb'))
def ev(q):
    w,lam=q; bg,tr=load(w,'cur',0); _,te=load(w,'rnd',77); M=Memory('black' if len(sys.argv)>9 else bg); M.build(tr+te); K=len(M.pal); V=M.build(tr+te,K); n=sum(len(e)-1 for e in te); T=V[:-n]; V=V[-n:]
    t0=time.time(); m=Model(K,lam).fit(T); t1=time.time()
    ok=[(m.step(st,a).g==advance(st,a,U,C).g).all() for st,a,U,C in V]; ch=[((U!=41)&(U!=0)).any() or C.any() for _,_,U,C in V]
    # 8-step rollouts from observed states
    r=[]; i=0
    while i+8<len(V):
        if V[i+8][0].t==V[i][0].t+8:
            s=V[i][0]
            for j in range(8): s=m.step(s,V[i+j][1])
            if any(ch[i:i+8]): r.append((s.g==V[i+8][0].g).all())
        i+=8
    return w,np.mean(ok),np.mean([o for o,c in zip(ok,ch) if c]),np.mean(r),t1-t0
import learn,os
learn.LOOK=os.environ.get('LOOK','0')=='1'
if __name__=='__main__':
    from multiprocessing import Pool
    for lam in map(float,sys.argv[1].split(',')):
        with Pool(2) as p: R=p.map(ev,[(w,lam) for w in (HOLD if 'hold' in sys.argv else DEV)],chunksize=1)
        print('lam',lam,'all %.3f chg %.3f roll8 %.3f fit %.1f'%tuple(np.mean([x[1:] for x in R],0)), ' '.join(f'{x[0]}:{x[2]:.2f}/{x[3]:.2f}' for x in R),flush=True)

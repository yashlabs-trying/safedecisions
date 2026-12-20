import sys,time; from split import DEV; from collect import *; from learn import *
for w in (sys.argv[1].split(',') if len(sys.argv)>1 and sys.argv[1] else DEV):
    tr=Col(250,0); run(w,'planning',tr,max_inter=300); te=Col(60,7); run(w,'planning',te,max_inter=300)
    M=Memory(tr.bg); T=M.build(tr.eps); [M.enc(g) for e in te.eps for _,g in e]; M=Memory(tr.bg); M.build(tr.eps+te.eps); K=len(M.pal)
    T=M.build(tr.eps,K); V=M.build(te.eps,K); t0=time.time(); m=Model(K).fit(T); t1=time.time()
    ok=[(m.step(st,a).g==advance(st,a,U,C).g).all() for st,a,U,C in V]; ch=[((U!=41)&(U!=0)).any() or C.any() for _,_,U,C in V]
    wr=[a[0] for (st,a,U,C),o in zip(V,ok) if not o]
    print(w,'all',round(np.mean(ok),3),'changed',round(np.mean([o for o,c in zip(ok,ch) if c]),3),'nchg',sum(ch),'unexpl',round(m.unexpl,2),'fit',round(t1-t0,1),'eval',round((time.time()-t1)/len(V)*1e3,1),'ms', {k:wr.count(k) for k in set(wr)})
    if len(sys.argv)>2: print(m.describe(M.pal))

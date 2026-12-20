from t_off import *; import cProfile,pstats,sys
w=sys.argv[1]; bg,tr=load(w,'cur',0); M=Memory(bg); M.build(tr); K=len(M.pal); V=M.build(tr,K); m=Model(K).fit(V)
S=[V[i] for i in range(100,1100,2)]
for st,a,U,C in S[:5]: m.step(st,a)
t=time.time(); [m.step(st,a) for st,a,U,C in S]; print(w,'ms/step',(time.time()-t)/len(S)*1e3)
p=cProfile.Profile(); p.enable(); [m.step(st,a) for st,a,U,C in S]; p.disable(); pstats.Stats(p,stream=sys.stdout).sort_stats('tottime').print_stats(14)

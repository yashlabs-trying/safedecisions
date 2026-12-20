import sys; from t_off import *; from diag2 import show
w=sys.argv[1]; nmax=int(sys.argv[2]); bg,tr=load(w,'cur',0); _,te=load(w,'rnd',77); M=Memory(bg); M.build(tr+te); K=len(M.pal); V=M.build(tr+te,K); n=sum(len(e)-1 for e in te); T=V[:-n]; V=V[-n:]
m=Model(K,.7).fit(T); print(dict(enumerate(M.pal)),'static',__import__('world').STATIC,'unexpl',m.unexpl); k=0; sk=int(sys.argv[3])
import collections; cnt=collections.Counter()
for st,a,U,C in V:
    p=m.step(st,a); tr_=advance(st,a,U,C)
    if (p.g!=tr_.g).any():
        k+=1; cnt[a[0]]+=1
        if sk<k<=sk+nmax:
            d=np.argwhere(p.g!=tr_.g); y0,x0=np.maximum(d.min(0)-3,0); y1,x1=d.max(0)+4
            print(a,'t',st.t,{q:st.G[q] for q in('la','ls','ln','lr','sck')}); show([st.g[y0:y1,x0:x1],p.g[y0:y1,x0:x1],tr_.g[y0:y1,x0:x1]],M.pal)
print(k,len(V),cnt)
if len(sys.argv)>4: print(m.describe(M.pal)[:int(sys.argv[4])])

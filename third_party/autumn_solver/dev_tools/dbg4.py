import sys,world; from harness import run; from plan import *
from diag2 import show
class D(PlanSolver):
    n=0
    def decide(s):
        q=len(s.q); a=super().decide()
        if not q:
            s.n+=1
            if s.n==int(sys.argv[2]):
                g=s.st.g; b=(g!=s.goal)&s.mask; print(dict(enumerate(s.M.pal)),'bad',[(int(x),int(y),'have',int(g[y,x]),'want',int(s.goal[y,x])) for y,x in np.argwhere(b)][:12],'G',s.st.G); print('AUTO',world.AUTO); print('off',Planner(s.m,s.goal,s.mask).off,'info',s.info); show([g,s.goal*s.mask],0); s.k=999
        return a
s=D(K=199,budget=299,tlim=40); r=run(sys.argv[1],'planning',s,max_inter=200)
st=s.st
for a in [('left',-1,-1),('click',1,1),('up',-1,-1),('click',2,1),('click',3,1)]:
    n=s.m.step(st,a); print(a,'md',st.G['md'],'->',n.G['md'],'row',n.g[1,:7]); st=n
print(Planner(s.m,s.goal,s.mask).cellclick, s.m.pool, {c:t.used for c,t in s.m.trees.items()}, len(s.m.cases)); print(s.m.describe(s.M.pal)[:1500])

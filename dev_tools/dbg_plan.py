import sys,time; from harness import run; from plan import *
import plan
class D(PlanSolver):
    def decide(s):
        q=len(s.q); t=time.time(); a=super().decide()
        if not q and s.k<int(sys.argv[2]): 
            P=Planner(s.m,s.goal,s.mask); print('k',s.k,'h_now %.2f'%P.h(s.st.g),s.info.get('h'),'exp',s.info.get('exp'),'qlen',len(s.q),'full',s.full,'t %.1f'%(time.time()-t),'nact',len(P.actions(s.st)),'spent %.0f'%s.spent,flush=True)
        return a
s=D(K=199,budget=299); r=run(sys.argv[1],'planning',s,max_inter=200); print(r['reward'],r['info'])

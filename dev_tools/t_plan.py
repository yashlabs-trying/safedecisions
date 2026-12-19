import sys; from split import *; from harness import run; from plan import PlanSolver
W=DEV if len(sys.argv)<2 else sys.argv[1].split(','); tot=0
for w in W:
    r=run(w,'planning',PlanSolver(),max_inter=300); tot+=r['reward']; print(w,r['reward'],r['secs'],'steps',r['steps'],r['info'],flush=True)
print(tot)

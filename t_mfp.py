import sys; from split import *; from harness import run; from mfp import MFPSolver
W=DEV if len(sys.argv)<2 else sys.argv[1].split(','); tot=0
for w in W:
    r=run(w,'mfp',MFPSolver(),max_inter=300); tot+=r['reward']; print(w,r['reward'],r['secs'],r['info'],flush=True)
print(tot)

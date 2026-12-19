import sys,json
from diag2 import *
w=sys.argv[1]; s=MFPSolver(); r=run(w,'mfp',s,max_inter=300); M=s.M; ix={c:i for i,c in enumerate(M.pal)}; ix['mask']=-31
print(M.pal, json.load(open(f'{DATA}/answers/{w}_mfp.json')), r['info'])
for a,g in s.obs[-int(sys.argv[2]):]: print(a); show([np.array([[ix[c] for c in q] for q in g])],M.pal)
cs=[np.array([[ix[c] for c in q] for q in c_]) for c_ in s.ch]; show(cs,M.pal)
print(s.m.describe(M.pal)[:int(sys.argv[3])])

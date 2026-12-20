import sys; from harness import *; from cd import CDSolver
class D(CDSolver):
    def act(s,o):
        if s.ph=='t': s.lastf=frames(o)
        return super().act(o)
from common import frames
for w in sys.argv[1:]:
    s=D(50); run(w,'cd',s); i=s.info['diverged']
    print(w,[(j,s.rec[j][0]) for j in range(max(1,i-30),i+1) if s.rec[j][0]!='noop'])
    a,b,c=s.rec[i-1][1],s.rec[i][1],s.lastf

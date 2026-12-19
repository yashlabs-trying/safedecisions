import sys; from harness import *; from cd import CDSolver; from common import frames
class D(CDSolver):
    e=0;l=[]
    def act(s,o):
        if s.ph=='t':
            s.l.append(len(frames(o)))
            if not frames(o) and not s.e: s.e=1; print('empty obs at',s.i,s.rec[s.i][0],repr(o[:200]))
        return super().act(o)
s=D(50); r=run(sys.argv[1],'cd',s); print([a for a in r['actions'][:51]]); print(s.l[:20], len(s.rec), r['info'])

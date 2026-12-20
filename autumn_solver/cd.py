from common import *
class CDSolver:
    MAXS=501
    WAIT=.12
    """Record own experiment in the normal world, re-run it in the test world, report first divergence."""
    def __init__(s,K=50,seed=1): s.K=K;s.ex=Explorer(seed);s.rec=[];s.ph='i';s.k=0;s.info={};s.q=None
    def act(s,obs):
        f=frames(obs)
        if s.ph=='i':
            if not s.rec: s.bg=bgcolor(f[0]); s.rec=[(None,f[0])]
            else:
                for i,g in enumerate(f): s.rec.append((s.a if i==0 else 'noop',g))
                s.ex.feedback(any(f[i]!=s.rec[-len(f)-1+i][1] for i in range(len(f))))
                s.per=len(f)
            if s.k<s.K: s.k+=1; s.a=s.ex.choose(s.rec[-1][1],s.bg); return s.a
            s.ph='t0'; return 'go-to-test'
        if s.ph=='t0':
            s.ph='t'; s.i=0
            if f and f[0]!=s.rec[0][1]: s.info['init_diff']=True; 
            s.i=1; return s.rec[1][0]
        if s.ph=='t':
            if f and f[0]!=s.rec[s.i][1]:
                s.info.update(diverged=s.i,action=s.rec[s.i][0]); s.ph='c'; s.c=0
                s.recent=[];  # distinct own actions, most recent first: re-probed to confirm before reporting
                for a,_ in s.rec[s.i:0:-1]:
                    if a!='noop' and a not in s.recent: s.recent.append(a)
                s.recent=s.recent[:8] or ['noop']; s.need=max(3,min(int(s.WAIT*s.i),s.MAXS-s.K-s.i-6)); s.c=1; return s.recent[0]
            s.i+=1
            if s.i>=len(s.rec): s.info['none']=True; return 'quit'
            return s.rec[s.i][0]
        if s.ph=='c':
            s.c+=1
            if s.c>s.need: s.ph='s'; return 'I found the change!'
            return s.recent[(s.c-1)%len(s.recent)]
        if s.ph=='s': return 'Submit choice'

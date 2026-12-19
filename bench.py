import sys,json,time,argparse,numpy as np
from split import DEV,HOLD
import harness
V=__import__('os').environ.get('CDV','2')
def job(q):
    w,t,seed,es,mi,ms=q
    try:
        if t=='cd':
            from cd import CDSolver
            if V=='2':
                from cd2 import CD2; CDSolver.MAXS=ms; s=CD2(seed=es)
            else:  CDSolver.MAXS=ms; s=CDSolver(seed=es,K=min(52,(ms-8)//9))
        elif t=='mfp':
            from mfp import MFPSolver; s=MFPSolver(seed=es,K=min(270,mi-1))
        else:
            from plan import PlanSolver; s=PlanSolver(seed=es,K=min(290,mi-1),budget=ms-min(290,mi-1)-3)
        r=harness.run(w,t,s,max_inter=mi,max_steps=ms,seed=seed)
    except Exception as e:
        import traceback; r=dict(world=w,task=t,reward=0.0,steps=-1,secs=0,info=dict(error=repr(e),tb=traceback.format_exc()[-700:]),actions=[],final='')
    r.update(env_seed=seed,explore_seed=es); return r
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--worlds',default='dev'); ap.add_argument('--tasks',default='cd,mfp,planning'); ap.add_argument('--seed',type=int,default=0)
    ap.add_argument('--es',default='0'); ap.add_argument('--mi',type=int,default=300); ap.add_argument('--ms',type=int,default=501); ap.add_argument('--out',default=''); ap.add_argument('-q',action='store_true'); a=ap.parse_args()
    W=dict(dev=DEV,hold=HOLD,all=sorted(DEV+HOLD)).get(a.worlds) or a.worlds.split(',')
    J=[(w,t,a.seed,int(e),a.mi,a.ms) for t in a.tasks.split(',') for e in a.es.split(',') for w in W]; R=[]
    from multiprocessing import Pool
    with Pool(2,maxtasksperchild=4) as p:
        for r in p.imap_unordered(job,J):
            R.append(r)
            if not a.q: print(r['world'],r['task'],r['explore_seed'],round(r['reward'],2),r['steps'],r['secs'],str(r['info'])[:230],flush=True)
    if a.out: open(a.out,'w').write('\n'.join(json.dumps(r,default=float) for r in R))
    for t in a.tasks.split(','):
        S=[sum(r['reward'] for r in R if r['task']==t and r['explore_seed']==int(e)) for e in a.es.split(',')]
        print('TOTAL',t,[round(x,2) for x in S],'mean',round(float(np.mean(S)),2),'pos',sum(r['reward']>0 for r in R if r['task']==t),'neg',sum(r['reward']<0 for r in R if r['task']==t),'of',len([1 for r in R if r['task']==t]))

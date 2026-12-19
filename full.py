"""Resumable frozen run: one JSON row per task, appended as it completes."""
import sys,json,os,subprocess
from bench import job
from split import DEV,HOLD
if __name__=='__main__':
    out,seed,es,mi,ms,tasks=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]),sys.argv[6].split(',')
    v=subprocess.run(['git','rev-parse','--short','HEAD'],capture_output=True,text=True).stdout.strip()
    done=set()
    if os.path.exists(out): done={(r['world'],r['task']) for r in map(json.loads,open(out))}
    J=[(w,t,seed,es,mi,ms) for t in tasks for w in sorted(DEV+HOLD) if (w,t) not in done]
    from multiprocessing import Pool
    with Pool(2,maxtasksperchild=2) as p:
        for r in p.imap_unordered(job,J):
            r.update(commit=v,max_inter=mi,max_steps=ms,split='dev' if r['world'] in DEV else 'sealed-first'); open(out,'a').write(json.dumps(r,default=float)+'\n')

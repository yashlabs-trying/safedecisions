"""Finish rows lost when the official interpreter itself crashes: one isolated attempt each, crash = 0. Then the random control."""
import json,sys,subprocess,os
if len(sys.argv)>1:
    import harness; from fresh_build import OUT; harness.DATA=OUT
    if sys.argv[1]=='job':
        from bench import job; r=job((sys.argv[2],sys.argv[3],0,int(sys.argv[4]),200,501)); open('results/fresh_v4.jsonl','a').write(json.dumps(r,default=float)+'\n')
    else:
        from fresh_run import rnd; print(json.dumps(rnd((sys.argv[2],sys.argv[3],int(sys.argv[4])))))
    sys.exit()
T=json.load(open('fresh/tasks.json')); done={(r['world'],r['task'],r['explore_seed']) for r in map(json.loads,open('results/fresh_v4.jsonl'))}
for w in T:
    for t in T[w]:
        for e in(0,1,2):
            if (w,t,e) in done: continue
            try: c=subprocess.run([sys.executable,__file__,'job',w,t,str(e)],timeout=280,capture_output=True).returncode
            except subprocess.TimeoutExpired: c='timeout'
            print(w,t,e,'exit',c,flush=True)
            if c: open('results/fresh_v4.jsonl','a').write(json.dumps(dict(world=w,task=t,reward=0.0,steps=-1,secs=0,info=dict(error=f'interpreter exit {c}'),actions=[],final='',env_seed=0,explore_seed=e))+'\n')
from concurrent.futures import ThreadPoolExecutor
def one(q):
    c=subprocess.run([sys.executable,__file__,'rnd',*map(str,q)],capture_output=True,text=True); return json.loads(c.stdout) if c.returncode==0 and c.stdout.strip() else [q[0],q[1],0]
with ThreadPoolExecutor(2) as p: C=list(p.map(one,[(w,t,s) for w in T for t in('planning','mfp') if t in T[w] for s in range(20)]))
json.dump(C,open('results/fresh_random_control.json','w')); print('control done')

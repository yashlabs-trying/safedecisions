"""One pass of the frozen solver on the fresh tasks; resumable, nothing is rerun."""
import json,os,sys,random,harness
from fresh_build import OUT
harness.DATA=OUT
from bench import job
def rnd(q):
    """control: acts at random with the same step budget (planning) / guesses one option (mfp)"""
    w,t,s=q; r=random.Random(f'{w}{s}')
    from common import frames
    class R:
        ph=0;info={}
        def act(z,o):
            if not z.ph: z.ph=1; return 'go-to-test'
            if t=='mfp': return 'step' if '"is_finished": false' in o else f'choose_option_{r.randrange(6)}'
            n=len(frames(o)[0]) if frames(o) else 16; return r.choice(['left','right','up','down','noop',f'click {r.randrange(n)} {r.randrange(n)}',f'click {r.randrange(n)} {r.randrange(n)}'])
    return w,t,harness.run(w,t,R(),max_inter=200,max_steps=302)['reward']
if __name__=='__main__':
    T=json.load(open(OUT+'/tasks.json')); f='results/fresh_v4.jsonl'; done=set()
    if os.path.exists(f): done={(r['world'],r['task'],r['explore_seed']) for r in map(json.loads,open(f))}
    J=[(w,t,0,e,200,501) for e in(0,1,2) for t in('cd','mfp','planning') for w in T if t in T[w] and (w,t,e) not in done]
    from multiprocessing import Pool
    with Pool(2,maxtasksperchild=2) as p:
        for r in p.imap_unordered(job,J): open(f,'a').write(json.dumps(r,default=float)+'\n')
        C=p.map(rnd,[(w,t,s) for w in T for t in('planning','mfp') if t in T[w] for s in range(20)])
    json.dump(C,open('results/fresh_random_control.json','w'))

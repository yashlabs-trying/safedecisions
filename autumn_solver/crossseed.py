"""Change detection with a DIFFERENT random seed in the test phase than during exploration (non-official stress test)."""
import sys,json,harness
from split import DEV,HOLD
_i=harness.CD.Initialize
def I(self,req,ctx): r=_i(self,req,ctx); self.seed='7'; return r
harness.CD.Initialize=I
from bench import job
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(2) as p: R=p.map(job,[(w,'cd',1,0,200,501) for w in sorted(DEV+HOLD)],chunksize=1)
    open('results/v4_cd_crossseed.jsonl','w').write('\n'.join(json.dumps(r,default=float) for r in R)+'\n')
    print('cross-seed CD raw',round(sum(r['reward'] for r in R),2),'pos',sum(r['reward']>0 for r in R),'neg',[r['world'] for r in R if r['reward']<0])

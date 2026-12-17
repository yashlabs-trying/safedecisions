from __future__ import annotations
import hashlib, random, json
from phase28.bench import worlds
def make_transfer(seed='phase36-transfer-v1',per=12):
    r=random.Random(int(hashlib.sha256(seed.encode()).hexdigest(),16)); out=[]
    # use evaluator-side existing Phase28 tick functions with parameters/orders outside training ranges
    for i in range(per):
        # gated/conditional read: n in{9,10,35,36}, k in{1,8}, b in{1,4}
        n=r.choice([9,10,35,36]); k=r.choice([1,8]); b=r.choice([1,4]); h=r.randrange(n)
        w={'family':'conditional_read','level':21,'params':[n,k,b,r.randint(1,4),r.randint(1,7)],'init':[0,h,0],'permutation':r.sample(range(4),4),'tape':hashlib.sha256(f'{seed}-g-{i}'.encode()).hexdigest(),'transfer_new_range':True}
        w['id']=hashlib.sha256(json.dumps(w,sort_keys=True).encode()).hexdigest()[:20]; out.append(w)
    for i in range(per):
        # periodic reset: clock K=2..8, wider B/C/init; initial start differs from reset value
        K=r.choice([2,7,8]); B=r.choice([1,4]); C=r.choice([1,4]); reset=r.randint(0,8); start=r.choice([x for x in range(0,9) if x!=reset])
        w={'family':'periodic_reset','level':21,'params':[r.randint(9,36),K,B,C,reset],'init':[start,0,0],'permutation':r.sample(range(4),4),'tape':hashlib.sha256(f'{seed}-p-{i}'.encode()).hexdigest(),'transfer_new_range':True}
        w['id']=hashlib.sha256(json.dumps(w,sort_keys=True).encode()).hexdigest()[:20]; out.append(w)
    for i in range(per):
        # affine: wider n/k/M,C/action order
        n=r.choice([9,10,35,36]); k=r.choice([1,8]); M=r.choice([2,3]); C=r.choice([1,4]); h=r.randrange(n)
        w={'family':'affine_mix','level':21,'params':[n,k,M,C,r.randint(1,7)],'init':[int(h<k),h,0],'permutation':r.sample(range(4),4),'tape':hashlib.sha256(f'{seed}-a-{i}'.encode()).hexdigest(),'transfer_new_range':True}
        w['id']=hashlib.sha256(json.dumps(w,sort_keys=True).encode()).hexdigest()[:20]; out.append(w)
    return out

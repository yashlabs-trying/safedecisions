import json,sys,collections
R=[json.loads(l) for f in sys.argv[1].split(',') for l in open(f)]
ans={}
from harness import DATA
for r in R:
    ans[r['world']]=json.load(open(f"{DATA}/answers/{r['world']}_mfp.json"))['correct_idx']
for b in('0.8','1.2','2.0','3.0'):
    for fl in(.004,.01,.03):
        o=[]
        for r in R:
            if 'sb' not in r['info']: continue
            S=[x+fl for x in r['info']['sb'][b]]; t=sum(S); p=[x/t for x in S]; k=p.index(max(p)); o.append((max(p),k==ans[r['world']]))
        line=[]
        for th in(.35,.4,.45,.5,.55,.6,.7): c=sum(1 for p,k in o if p>=th and k); w=sum(1 for p,k in o if p>=th and not k); line.append(f'{th}:{c}-{w}={c-w}')
        print(b,fl,'argmax right',sum(k for _,k in o),'/',len(o),' '.join(line))
d=collections.defaultdict(list)
for r in sorted(R,key=lambda r:r['explore_seed']):
    S=[x+.01 for x in r['info']['sb']['2.0']]; t=sum(S); p=[x/t for x in S]; a=ans[r['world']]; d[r['world']].append((p.index(max(p))==a,round(max(p),2),round(p[a],2)))
for w in sorted(d): print(w,d[w])

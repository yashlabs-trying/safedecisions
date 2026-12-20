import json,sys
from split import DEV
for f in sys.argv[1:]:
    R=[json.loads(l) for l in open(f)]; print('##',f,len(R),'tasks',{r.get('commit') for r in R}); T=0
    for t in('cd','mfp','planning'):
        q=[r for r in R if r['task']==t]; s=sum(r['reward'] for r in q); T+=s
        d=sum(r['reward'] for r in q if r['world'] in DEV)
        print(f"{t:9} raw {s:6.2f}/{len(q)}  pos {sum(r['reward']>0 for r in q)} neg {sum(r['reward']<0 for r in q)} zero {sum(r['reward']==0 for r in q)} | dev {d:.2f} other {s-d:.2f} | errors {sum('error' in r['info'] for r in q)} | max secs {max([r['secs'] for r in q] or [0])}")
    print('TOTAL raw',round(T,2),'=',round(100*T/60,1),'%')

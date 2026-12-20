import json,sys,collections
from split import DEV
from harness import DATA
for w in DEV:
    d=json.load(open(f'{DATA}/prompts/{w}_mfp.json'))
    o=d['observations']; n=len(o[0]['masked_grid'])
    a=[ (x.get('action')or{}).get('type','-')+('%s,%s'%(x['action']['x'],x['action']['y']) if (x.get('action')or{}).get('type')=='click' else '') for x in o]
    nm=[sum(c==0 for r in x['masked_grid'] for c in r) for x in o]
    print(w,'keys',[k for k in d if k not in('observations','choices')],'T',len(o),'masked/frame',nm[:3],'..',nm[-12:],'nch',len(d['choices']))
    print('  ',collections.Counter(x.split('k')[0][:4] if x.startswith('cl') else x for x in a), a[-8:])

import json,sys
from split import DEV
from harness import DATA,run
ab={}
def ch(c,tab):
    if c in('black',): return '.'
    if c=='mask': return '?'
    if c not in tab: tab[c]='ABCDEFGHIJKLMNOPQRSTUVWXYZ'[len(tab)]
    return tab[c]
class S:
    def __init__(s): s.o=[];s.k=0
    def act(s,o):
        s.o.append(o); s.k+=1
        return ['noop','noop'][s.k-1] if s.k<3 else None
for w in DEV:
    s=S(); run(w,'planning',s)
    tab={}
    import re
    g=json.loads(s.o[0][s.o[0].index('[['):]); n=len(g)
    d=json.load(open(f'{DATA}/prompts/{w}_planning.json')); cd=__import__('yaml').safe_load(open(DATA+'/color_dict.yaml'))
    goal=[[cd[c] for c in r] for r in d['goal']]; mk=d['mask']
    print(w,n,'frames/act',s.o[1].count('Frame time'))
    for i in range(n): print(''.join(ch(c,tab) for c in g[i]),' ',''.join(ch(c,tab) if mk[i][j] else ' ' for j,c in enumerate(goal[i])))
    print(tab)

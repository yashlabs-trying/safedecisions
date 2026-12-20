import re,json,collections
G=re.compile(r'\[\[.*?\]\]',re.S)
def frames(obs): return [tuple(tuple(r) for r in json.loads(g)) for g in G.findall(obs)]
def bgcolor(g):
    c=collections.Counter(x for r in g for x in r); n=sum(c.values())
    return 'black' if c['black']>=.05*n else c.most_common(1)[0][0]   # black is Autumn's default background
def comps(g,bg):
    n=len(g);seen=set();out=[]
    for y in range(n):
        for x in range(n):
            if g[y][x]==bg or (x,y) in seen: continue
            c=g[y][x];st=[(x,y)];seen.add((x,y));cells=[]
            while st:
                a,b=st.pop();cells.append((a,b))
                for dx,dy in((1,0),(-1,0),(0,1),(0,-1)):
                    p=(a+dx,b+dy)
                    if 0<=p[0]<n and 0<=p[1]<n and p not in seen and g[p[1]][p[0]]==c: seen.add(p);st.append(p)
            out.append((c,sorted(cells)))
    return out
class Explorer:
    """Novelty-driven probe choice: every (kind,target colour,context) gets tried, least-tried first."""
    def __init__(s,seed=1):
        import random; s.r=random.Random(seed); s.n=collections.Counter(); s.eff=collections.Counter(); s.last=None; s.burst=[]
    def options(s,g,bg):
        n=len(g);o=[('noop','noop')]+[(a,a) for a in('left','right','up','down')]
        for c,cells in comps(g,bg):
            x,y=s.r.choice(cells); o.append((f'click:{c}:{min(len(cells),4)}',f'click {x} {y}'))
        fr=[(x,y) for y in range(n) for x in range(n) if g[y][x]==bg]
        if fr:
            x,y=s.r.choice(fr); o.append(('click:empty',f'click {x} {y}'))
            x,y=s.r.choice([p for p in fr if p[1]<max(3,n//3)] or fr); o.append(('click:emptytop',f'click {x} {y}'))
        return o
    def choose(s,g,bg):
        """Least-tried probe first, with bursts: after clicking something coloured, test whether it
        switched a hidden mode by clicking empty space a few times; repeat effective probes."""
        o=dict(); opts=s.options(g,bg); s.r.shuffle(opts)
        for k,a in opts: o.setdefault(k,a)
        if not getattr(s,'started',0): s.started=1; s.burst=[]; s.last='noop'; return 'noop'
        while s.burst:
            k=s.burst.pop(0)
            if k in o: s.n[k]+=1; s.last=k; return o[k]
        AR=('left','right','up','down'); an=sum(s.n[k] for k in AR); ae=sum(s.eff[k] for k in AR)
        en=s.n['click:empty']+s.n['click:emptytop']; ee=s.eff['click:empty']+s.eff['click:emptytop']
        def sc(k):   # whole input families that never did anything get dropped quickly
            dead=(k in AR and an>=6 and ae==0) or (k.startswith('click:empty') and en>=5 and ee==0)
            return (s.n[k]+1)/(1+min(s.eff[k],4)*.5)/(1.0 if k!='noop' else .6)*(4 if dead else 1)
        k=min(o,key=sc); s.n[k]+=1; s.last=k
        if k.startswith('click:') and 'empty' not in k and s.r.random()<.5:
            s.burst=[s.r.choice(['click:empty','click:emptytop'])]*s.r.choice([1,2,3])
        elif s.r.random()<.3: s.burst=[k]*s.r.choice([1,2])
        return o[k]
    def feedback(s,changed):
        if s.last and changed: s.eff[s.last]+=1

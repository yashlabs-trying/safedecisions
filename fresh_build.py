"""Blind task builder for worlds never used in development. Prints only counts, never world contents.
PRE-REGISTERED: worlds = Autumn.cpp/tests programs with similarity < 0.7 to every public world; solver frozen at 9a1f858;
env seed 0, 200 interaction / 501 total steps, exploration seeds 0,1,2, all reported, no reruns after seeing results."""
import os,re,json,random,shutil,sys
import harness
from harness import DATA
from python_examples.autumnbench.interpreter_module import Interpreter
from python_examples.autumnbench.autumnstdlib import autumnstdlib
from python_examples.autumnbench.env_utils import render_grid,load_yaml_to_dict,interpreter_action_to_text
from fresh_overlap import table,B
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'fresh'); CD=load_yaml_to_dict(DATA+'/color_dict.yaml'); S2I={v:k for k,v in CD.items()}
class W:
    def __init__(s,prog,seed=0,ev=''):
        s.i=Interpreter(); m=s.i.run_script(prog,autumnstdlib,ev,seed)
        if 'Error' in m: raise RuntimeError('script')
        s.ev=ev; s.trig=False
    def g(s): return render_grid(json.loads(s.i.render_all()),background_color=s.i.get_background(),color_dict=S2I)
    def test(s): s.trig|='true' in s.i.evaluate_to_string(s.ev)
    def step(s,a):
        if s.ev: s.test()
        interpreter_action_to_text(s.i,a)
        if s.ev: s.test()
        s.i.step(); return s.g()
def policy(r,g,bg):
    n=len(g); u=r.random()
    if u<.5: return 'noop'
    if u<.72: return r.choice(['left','right','up','down'])
    oc=[(x,y) for y in range(n) for x in range(n) if g[y][x]!=bg]
    x,y=r.choice(oc) if oc and r.random()<.5 else (r.randrange(n),r.randrange(n)); return f'click {x} {y}'
def bgc(w): return w.i.get_background()
def ints(g): return [[S2I.get(c,1) for c in r] for r in g]
def box(cells): xs=[x for x,y in cells]; ys=[y for x,y in cells]; return min(xs),min(ys),max(xs),max(ys)
def planning(prog,r):
    w=W(prog); g0=w.g(); n=len(g0); noop=[w.step('noop') for _ in range(300)]
    for _ in range(400):
        w=W(prog); g=g0; A=[]
        for _ in range(r.randint(8,30)): a=policy(r,g,bgc(w)); g=w.step(a); A.append(a)
        d=[(x,y) for y in range(n) for x in range(n) if g[y][x]!=g0[y][x]]
        if len(d)<2 or sum(a!='noop' for a in A)<2: continue
        x0,y0,x1,y1=box(d); cells=[(x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)]
        if any(all(h[y][x]==g[y][x] for x,y in cells) for h in noop): continue   # would solve itself
        mask=[[int(x0<=x<=x1 and y0<=y<=y1) for x in range(n)] for y in range(n)]
        return dict(type='planning',goal=ints(g),mask=mask)
def mfp(prog,r):
    for _ in range(200):
        sd=r.randrange(1,10**6); T=r.randint(12,60); m=r.randint(3,8); w=W(prog,sd); F=[w.g()]; A=[None]; n=len(F[0])
        for _ in range(T): a=policy(r,F[-1],bgc(w)); F.append(w.step(a)); A.append(a)
        d={(x,y) for i in range(len(F)-m-1,len(F)-1) for y in range(n) for x in range(n) if F[i][y][x]!=F[i+1][y][x]}
        if not d: continue
        x0,y0,x1,y1=box(d); x0=max(0,x0-1); y0=max(0,y0-1); x1=min(n-1,x1+1,x0+6); y1=min(n-1,y1+1,y0+6)
        cut=lambda g:tuple(tuple(S2I.get(g[y][x],1) for x in range(x0,x1+1)) for y in range(y0,y1+1)); ok=cut(F[-1]); pool=set()
        for k in range(60):     # plausible alternatives: same start, different late actions or different randomness
            w=W(prog,sd if k%2 else r.randrange(1,10**6)); g=w.g(); br=len(A)-r.randint(1,min(m+4,T))
            for i,a in enumerate(A[1:],1): g=w.step(a if i<br or r.random()<.4 else policy(r,g,bgc(w)))
            pool.add(cut(g))
        pool|={cut(f) for f in F[-12:]}; pool.discard(ok)
        if len(pool)<5: continue
        pool=sorted(pool); r.shuffle(pool); ch=pool[:5]+[ok]; r.shuffle(ch); obs=[]
        for i,(f,a) in enumerate(zip(F,A)):
            q=ints(f)
            if i>=len(F)-m:
                for y in range(y0,y1+1):
                    for x in range(x0,x1+1): q[y][x]=0
            o=dict(masked_grid=q)
            if a: p=a.split(); o['action']=dict(type='click',x=int(p[1]),y=int(p[2])) if p[0]=='click' else dict(type=a)
            obs.append(o)
        return dict(type='masked_frame_prediction',observations=obs,choices=ch),dict(correct_idx=ch.index(ok))
def sx(s,i):
    """end index of the expression starting at i"""
    if s[i]!='(':
        j=i
        while s[j] not in ' \n\t()': j+=1
        return j
    d=0; j=i; q=False
    while True:
        c=s[j]
        if c=='"': q=not q
        elif not q: d+=(c=='(')-(c==')')
        j+=1
        if d==0: return j
def change(prog,r):
    p=re.sub(r';[^\n]*','',prog); on=[m.start() for m in re.finditer(r'\(on\s',p)]
    if not on: return None
    for _ in range(60):
        i=r.choice(on); N=r.randint(2,5); a=i+4; e=sx(p,a); ev=p[a:e]; end=sx(p,i); body=p[e:end-1]; mode=r.choice(['stop','flip']); alt=''
        if mode=='flip':
            sw={'moveLeft':'moveRight','moveRight':'moveLeft','moveUp':'moveDown','moveDown':'moveUp'}
            nb=re.sub(r'move(Left|Right|Up|Down)',lambda m:sw[m.group(0)],body)
            if nb==body: nb=re.sub(r'(?<=\s)-1(?=[\s)])|(?<=\s)1(?=[\s)])',lambda m:'1' if m.group(0)=='-1' else '-1',body)
            if nb==body: continue
            alt=f' (on (& {ev} (>= cntz {N})) {nb})'
        new=f'(on (& {ev} (< cntz {N})) {body}){alt} (on {ev} (= cntz (+ (prev cntz) 1)))'
        q=p[:i]+new+p[end:]; f0=q.index('(on '); q=q[:f0]+'(: cntz Number) (= cntz (initnext 0 (prev cntz))) '+q[f0:]; cond=f'& {ev} (>= cntz {N})'
        good=0; bad=False
        try:
            for k in range(6):
                u=W(prog); v=W(q,0,cond); g=u.g(); bad|=g!=v.g()
                for t in range(250):
                    act='noop' if t==0 else policy(r,g,bgc(u)); g=u.step(act); h=v.step(act)
                    if g!=h: good+=v.trig; bad|=not v.trig; break
                if bad: break
        except Exception: bad=True
        if not bad and good>=2: return q,cond
def main(only=None):
    if not only: shutil.rmtree(OUT,ignore_errors=True)
    [os.makedirs(f'{OUT}/{d}',exist_ok=True) for d in('programs','prompts','answers')]; shutil.copy(DATA+'/color_dict.yaml',OUT); made={}
    for name,_,near,v in table():
        if v>=.7: continue
        if not only:
            import subprocess; c=subprocess.run([sys.executable,__file__,name],capture_output=True,text=True); print(c.stdout.strip() or f'{name} crashed the official interpreter'); continue
        if name!=only: continue
        prog=open(f'{B}/Autumn.cpp/tests/{name}.sexp').read(); r=random.Random('fresh-'+name); t=[]
        J=lambda d,o:json.dump(o,open(f'{OUT}/{d}.json','w'))
        open(f'{OUT}/programs/{name}.sexp','w').write(prog)
        for k,f in(('planning',planning),('mfp',mfp),('cd',change)):
            import signal
            def late(*_): raise TimeoutError
            signal.signal(signal.SIGALRM,late); signal.alarm(int(os.environ.get('CAP','100')))
            try: x=f(prog,r)
            except Exception as e: x=None; print(name,k,'build error',type(e).__name__,str(e)[:60])
            signal.alarm(0)
            if not x: continue
            t.append(k)
            if k=='planning': J(f'prompts/{name}_planning',x)
            elif k=='mfp': J(f'prompts/{name}_mfp',x[0]); J(f'answers/{name}_mfp',x[1])
            else: open(f'{OUT}/programs/{name}_change_detection_wrong_program.sexp','w').write(x[0]); J(f'answers/{name}_change_detection',dict(condition=x[1]))
        made[name]=t; print(name,t,flush=True)
    if not only:   # keep only worlds whose process finished
        for p in os.listdir(OUT+'/programs'):
            w=p[:-5]
            if 'wrong' in p: continue
            made[w]=[k for k,q in(('planning',f'prompts/{w}_planning.json'),('mfp',f'answers/{w}_mfp.json'),('cd',f'answers/{w}_change_detection.json')) if os.path.exists(f'{OUT}/{q}')]
        json.dump({k:v for k,v in made.items() if v},open(OUT+'/tasks.json','w'))
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else None)

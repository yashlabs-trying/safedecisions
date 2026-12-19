import sys; from harness import *; from common import frames
W=sys.argv[1]; acts=sys.argv[2].split(','); which=sys.argv[3]
class S:
    def __init__(s): s.k=0; s.f=[]; s.acts=(['go-to-test']+acts) 
    def act(s,o):
        f=frames(o); s.f+=f[-1:]
        if s.k>=len(s.acts): return None
        s.k+=1; return s.acts[s.k-1]
def show(g,tab):
    out=[]
    for r in g:
        out.append(''.join(tab.setdefault(c,'.ABCDEFGHIJKLMNOP'[len(tab)]) for c in r))
    return out
s=S(); r=run(W,which,s)
tab={}; fr=[show(g,tab) for g in s.f[1:]]
for i in range(0,len(fr),8):
    blk=fr[i:i+8]; print(' '.join((['start']+acts)[i+j][:len(blk[0][0])].ljust(len(blk[0][0])) for j in range(len(blk))))
    for y in range(len(blk[0])): print(' '.join(b[y] for b in blk))
print(tab)

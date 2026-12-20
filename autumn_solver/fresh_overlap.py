"""Blind overlap check: prints names and similarity only, never contents."""
import re,glob,os,difflib
B=os.environ.get('AB',os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P=B+'/MARAProtocol/python_examples/autumnbench/example_benchmark/programs/'
def tok(f):
    s=re.sub(r';[^\n]*','',open(f).read()); return re.findall(r'[()]|"[^"]*"|[^\s()]+',s)
pub={os.path.basename(f)[:-5]:tok(f) for f in glob.glob(P+'*.sexp') if 'wrong' not in f}
def sim(a,b): return difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
def table():
    R=[]
    for f in sorted(glob.glob(B+'/Autumn.cpp/tests/*.sexp')):
        t=tok(f); k,v=max(((k,sim(t,q)) for k,q in pub.items()),key=lambda x:x[1]); R.append((os.path.basename(f)[:-5],len(t),k,round(v,2)))
    return R
if __name__=='__main__':
    for r in table(): print(*r)

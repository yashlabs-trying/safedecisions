import json,random
import os
m=json.load(open(os.path.abspath(os.environ.get('MARA_ROOT',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','MARAProtocol')))+'/python_examples/autumnbench/example_benchmark/manifest_public.json'))
w=sorted({f['program'] for f in m['files']})
random.Random(20261219).shuffle(w)
DEV=sorted(w[:10]); HOLD=sorted(w[10:])
if __name__=='__main__': print('DEV',DEV); print('HOLD',HOLD)

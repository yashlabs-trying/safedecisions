"""Shared official Autumn planning training adapter: legal text parser, raw-output logging, prefix-state subgoals."""
from __future__ import annotations
import sys,os,json,re,time,tempfile,logging
from pathlib import Path
MARA=os.environ.get('MARA_ROOT','/Users/harshvardhansinghshekhawat/autumnbench-pilot')
if MARA not in sys.path: sys.path.insert(0,MARA)
logging.disable(logging.CRITICAL)
from python_examples.autumnbench.environment_interfaces import MARACompositeAutumnPlanningServicer,env_pb2,env_service_pb2 as es
DATA=MARA+'/python_examples/autumnbench/example_benchmark'
ALPHA='abcdefghijklmnopqrstu'
ACTION_RE=re.compile(r'\b(go-to-test|left|right|up|down|noop|quit|click\s+\d+\s+\d+|[lrudn gqc][a-u]{0,2})\b',re.I)
LEGAL_SYSTEM=('You control an Autumn grid puzzle. Reply with exactly ONE code and nothing else. '
              'Codes: l=left, r=right, u=up, d=down, n=noop, g=go-to-test, q=quit, click=c<col-letter><row-letter> with a=0,b=1,...,u=20. '
              'Use g only in interactive phase; after g use l/r/u/d/n/q/click code. No explanation.')
MAP={'l':'left','r':'right','u':'up','d':'down','n':'noop','g':'go-to-test','q':'quit'}
LONG={'left':'left','right':'right','up':'up','down':'down','noop':'noop','go-to-test':'go-to-test','quit':'quit'}
def to_official(tok):
    tok=tok.strip().lower()
    if tok in LONG: return LONG[tok]
    m=re.fullmatch(r'click\s+(\d+)\s+(\d+)',tok)
    if m: return f'click {m.group(1)} {m.group(2)}'
    if len(tok)==3 and tok[0]=='c' and tok[1] in ALPHA and tok[2] in ALPHA:
        return f'click {ALPHA.index(tok[1])} {ALPHA.index(tok[2])}'
    if tok in MAP: return MAP[tok]
    return None
def parse_action(raw:str,phase:str):
    t=(raw or '').strip().lower()
    cand=re.findall(r'click\s+\d+\s+\d+|[a-z][a-z-]*',t)
    for x in cand:
        a=to_official(x)
        if a is None: continue
        if a=='go-to-test' and phase=='planning_test': continue
        return a,None
    return None,'no_legal_token'
class AutumnEnv:
    def __init__(self,world:str,seed:int=1,max_inter:int=20,logging_dir=None):
        self.world=world; self.seed=seed; self.max_inter=max_inter; self.logging_dir=logging_dir or tempfile.mkdtemp(prefix='a57_')
        self.env=MARACompositeAutumnPlanningServicer(); self.steps=0; self.reward=0.0; self.terminal=False; self.obs=''
    def reset(self,prefix=()):
        self.env=MARACompositeAutumnPlanningServicer()
        cfg={'env_name':self.world,'stack_frames':'true','skip_frames':'false','render_mode':'text','logging_path':self.logging_dir,'seed':str(self.seed),'data_dir':DATA,'max_interaction_steps':str(self.max_inter)}
        self.env.Initialize(es.InitializeRequest(env_type=env_pb2.REACTIVE,config=cfg),{})
        self.obs=self.env.Reset(es.ResetRequest(),{}).initial_observation.text_data; self.steps=0; self.reward=0.0; self.terminal=False
        for a in prefix: self.step(a)
        return self.obs
    def phase(self):
        if '"highlight_mask"' in self.obs or 'goal state' in self.obs.lower() or 'interaction phase is over' in self.obs.lower(): return 'planning_test'
        return 'interactive'
    def step(self,action:str):
        r=self.env.Step(es.StepRequest(action=env_pb2.Action(text_data=action)),{}); self.steps+=1; self.obs=r.observation.text_data; self.reward=float(r.reward); self.terminal=bool(r.is_terminal); return r.reward,r.is_terminal,self.obs
    def legal_prompt_observation(self): return self.obs[-6000:]

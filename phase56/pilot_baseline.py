from __future__ import annotations
import json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path('third_party/autumn_solver').resolve()))
import torch
from transformers import AutoTokenizer,AutoModelForCausalLM
from harness import run
from split import DEV,HOLD
PIN=json.load(open('reports/phase56-qwen-cheaprl-comparison/model_pin.json'))
TOK=AutoTokenizer.from_pretrained(PIN['snapshot'],local_files_only=True)
MODEL=AutoModelForCausalLM.from_pretrained(PIN['snapshot'],local_files_only=True,torch_dtype=torch.float16).to('mps'); MODEL.eval()
ACTIONS=['go-to-test','left','right','up','down','noop','quit']
class QwenSolver:
    def __init__(self): self.log=[]; self.turns=0
    def act(self,obs):
        p=('Interactive board phase' if 'interactive phase' in obs.lower() else 'Test phase')
        msgs=[{'role':'system','content':'You control an Autumn grid puzzle. Reply with exactly ONE legal action and nothing else. Legal actions: '+', '.join(ACTIONS)+'. Use go-to-test to begin the goal phase, then left/right/up/down/noop/quit.'},{'role':'user','content':p+'\nObservation:\n'+obs[-6000:]}]
        prompt=TOK.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True); inp=TOK(prompt,return_tensors='pt').to('mps'); t=time.time()
        with torch.no_grad(): out=MODEL.generate(**inp,max_new_tokens=5,do_sample=False,pad_token_id=TOK.eos_token_id)
        text=TOK.decode(out[0][inp.input_ids.shape[1]:],skip_special_tokens=True).strip(); dt=time.time()-t
        m=re.search(r'\b(go-to-test|left|right|up|down|noop|quit)\b',text.lower()); a=m.group(1) if m else None
        self.turns+=1; self.log.append({'turn':self.turns,'phase':p,'raw':text,'action':a,'valid':a is not None,'sec':round(dt,3)})
        return a if a else 'noop'
    @property
    def info(self): return {'turns':self.turns,'invalid':sum(not x['valid'] for x in self.log),'raw': [x['raw'] for x in self.log[:8]],'per_turn_sec':[x['sec'] for x in self.log]}
if __name__=='__main__':
    worlds=(DEV[:2]+HOLD[:1]); out=[]
    for w in worlds:
        s=QwenSolver(); t=time.time(); r=run(w,'planning',s,max_inter=20,max_steps=12,seed=1,stack=True); r['model']='Qwen2.5-0.5B-Instruct'; r['solver_turns']=s.info; r['wall_s']=round(time.time()-t,2); out.append(r); print(w,'reward',r['reward'],'steps',r['steps'],'invalid',s.info['invalid'],'wall',r['wall_s'],flush=True)
    Path('reports/phase56-qwen-cheaprl-comparison/baseline_A.json').write_text(json.dumps(out,indent=1,default=str))

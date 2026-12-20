import json,time,sys,random
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path('.').resolve()))
from phase57.adapter import AutumnEnv,parse_action,LEGAL_SYSTEM,to_official
from phase58.grammar import Grammar,grid_dims,ConstrainedLogitsProcessor
import torch
from transformers import AutoTokenizer,AutoModelForCausalLM
PIN=json.load(open('reports/phase56-qwen-cheaprl-comparison/model_pin.json'))
tok=AutoTokenizer.from_pretrained(PIN['snapshot'],local_files_only=True); tok.padding_side='left'
if tok.pad_token is None: tok.pad_token=tok.eos_token
model=AutoModelForCausalLM.from_pretrained(PIN['snapshot'],local_files_only=True,torch_dtype=torch.float16).to('mps'); model.eval()
def prompt_for(obs,phase):
    msgs=[{'role':'system','content':LEGAL_SYSTEM},{'role':'user','content':f'Phase: {phase}\nObservation:\n{obs[-6000:]}'}]
    return tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
STATES=[('after_goto_right',['go-to-test','right'],'d'),('after_goto_down',['go-to-test','down'],'r')]
def setup_state(name,prefix):
    env=AutumnEnv('7WWW9',seed=1,max_inter=20); obs=env.reset(prefix=prefix); phase=env.phase(); h,w=grid_dims(obs); g=Grammar(tok,phase,h,w); return env,obs,phase,h,w,g
# grammar exhaustive test on max 21x21 phase planning_test and interactive + boundary clicks
all_gram=[]
for phase,height,width in [('interactive',21,21),('planning_test',16,16),('planning_test',7,7)]:
    g=Grammar(tok,phase,height,width); bad=[]; maxlen=0; clicks=0
    for code in g.codes:
        ids=tok(code,add_special_tokens=False).input_ids; long=to_official(code); parsed,err=parse_action(code,phase)
        # simulate allowed path
        node=g.root; ok=True
        for tid in ids:
            if tid not in node: ok=False; break
            node=node[tid]
        if not(ok and node.get('_end') and parsed==long and err is None): bad.append((code,parsed,long,err))
        maxlen=max(maxlen,len(ids)); clicks+=long.startswith('click ')
    all_gram.append({'phase':phase,'height':height,'width':width,'actions':len(g.codes),'clicks':clicks,'max_tokens':maxlen,'token_limit_ok':maxlen<=5,'all_parse_and_trie_terminal':len(bad)==0,'bad':bad[:10]})
# sampling helpers
def ordinary_generate(prompt,seed_group):
    inp=tok(prompt,return_tensors='pt').to('mps'); outs=[]
    torch.manual_seed(seed_group)
    with torch.no_grad():
        for _ in range(4):
            o=model.generate(**inp,max_new_tokens=5,do_sample=True,temperature=0.9,top_p=0.95,pad_token_id=tok.eos_token_id)
            ids=[int(x) for x in o[0][inp.input_ids.shape[1]:].tolist()]; raw=tok.decode(ids,skip_special_tokens=True).strip(); outs.append((ids,raw))
    return outs
def constrained_generate(prompt,seed_group,grammar):
    inp=tok(prompt,return_tensors='pt').to('mps'); outs=[]; plen=inp.input_ids.shape[1]; torch.manual_seed(seed_group)
    with torch.no_grad():
        for _ in range(4):
            o=model.generate(**inp,max_new_tokens=8,do_sample=True,temperature=0.9,top_p=0.95,pad_token_id=tok.eos_token_id,
                             logits_processor=__import__('transformers').LogitsProcessorList([ConstrainedLogitsProcessor(grammar,plen)]))
            ids=[int(x) for x in o[0][plen:].tolist() if int(x)!=tok.eos_token_id]
            raw=tok.decode(ids,skip_special_tokens=True).strip(); outs.append((ids,raw))
    return outs
def eval_action(prefix,parsed):
    e2=AutumnEnv('7WWW9',seed=1,max_inter=20); e2.reset(prefix=prefix)
    if parsed is None: return 0.0,False,False
    rw,term,_=e2.step(parsed); return float(rw),bool(term),True
out={'model':PIN,'world':'7WWW9','seed':1,'grammar_tests':all_gram}
# uniform legal control
uniform=[]
for gi in range(16):
    name,prefix,needed=STATES[gi%2]; env,obs,phase,h,w,g=setup_state(name,prefix); rng=random.Random(5000+gi); samples=[]
    for ri in range(4):
        code=rng.choice(g.codes); parsed,err=parse_action(code,phase); rw,term,sent=eval_action(prefix,parsed); samples.append({'code':code,'parsed':parsed,'valid':parsed is not None,'reward':rw,'terminal':term})
    uniform.append({'group':gi,'state':name,'prefix':prefix,'needed':needed,'samples':samples,'rewards':[s['reward'] for s in samples]})
# ordinary and constrained matched runs
runs={}
for arm in ['ordinary','constrained']:
    groups=[]; t0=time.time(); real_actions=0; successes=0; valid=0
    for gi in range(16):
        name,prefix,needed=STATES[gi%2]; env,obs,phase,h,w,g=setup_state(name,prefix); prompt=prompt_for(obs,phase)
        outs=ordinary_generate(prompt,1000+gi) if arm=='ordinary' else constrained_generate(prompt,1000+gi,g)
        samples=[]
        for ri,(ids,raw) in enumerate(outs):
            parsed,err=parse_action(raw,phase); rw,term,sent=eval_action(prefix,parsed)
            valid+=int(parsed is not None); real_actions+=int(sent); successes+=int(rw>0)
            samples.append({'ids':ids,'raw':raw,'parsed':parsed,'valid':parsed is not None,'error':err,'reward':rw,'terminal':term,'sent_official_action':sent})
        rs=[s['reward'] for s in samples]; groups.append({'group':gi,'state':name,'prefix':prefix,'needed':needed,'samples':samples,'rewards':rs,'mixed':len(set(rs))>1,'all_equal':len(set(rs))==1})
    runs[arm]={'groups':groups,'wall_s':round(time.time()-t0,2),'valid_count':valid,'official_actions_sent':real_actions,'official_successes':successes,'successes_per_64_attempts':successes/64,'successes_per_official_action':successes/max(1,real_actions),'mixed_groups':sum(x['mixed'] for x in groups),'mean_reward':sum(s['reward'] for x in groups for s in x['samples'])/64,'mean_decode_tokens':sum(len(s['ids']) for x in groups for s in x['samples'])/64}
# uniform sum
uv=sum(s['valid'] for x in uniform for s in x['samples']); ua=sum(1 for x in uniform for s in x['samples'] if s['valid']); us=sum(1 for x in uniform for s in x['samples'] if s['reward']>0); um=sum(len(set(x['rewards']))>1 for x in uniform)
out['uniform_legal_control']={'groups':16,'attempts':64,'valid_count':uv,'official_actions_sent':ua,'official_successes':us,'successes_per_64_attempts':us/64,'successes_per_official_action':us/max(1,ua),'mixed_groups':um,'mean_reward':sum(s['reward'] for x in uniform for s in x['samples'])/64,'by_subgoal':{name:{'successes':sum(s['reward']>0 for x in uniform if x['state']==name for s in x['samples']),'actions':sum(s['valid'] for x in uniform if x['state']==name for s in x['samples'])} for name,_,_ in STATES},'groups_data':uniform}
out['runs']=runs
Path('reports/phase58-legal-action-rl/grammar_signal.json').write_text(json.dumps(out,indent=1,default=str))
print(json.dumps({'grammar':all_gram,'ordinary':{k:v for k,v in runs['ordinary'].items() if k!='groups'},'constrained':{k:v for k,v in runs['constrained'].items() if k!='groups'},'uniform':{k:v for k,v in out['uniform_legal_control'].items() if k!='groups_data'}},indent=1))

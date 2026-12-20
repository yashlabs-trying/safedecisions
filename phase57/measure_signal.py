import json,time,random,sys
from pathlib import Path
sys.path.insert(0,'.')
from phase57.adapter import AutumnEnv,parse_action,LEGAL_SYSTEM
import torch
from transformers import AutoTokenizer,AutoModelForCausalLM
PIN=json.load(open('reports/phase56-qwen-cheaprl-comparison/model_pin.json'))
tok=AutoTokenizer.from_pretrained(PIN['snapshot'],local_files_only=True); tok.padding_side='left'
if tok.pad_token is None: tok.pad_token=tok.eos_token
model=AutoModelForCausalLM.from_pretrained(PIN['snapshot'],local_files_only=True,torch_dtype=torch.float16).to('mps'); model.eval()
def prompt_for(obs,phase):
    msgs=[{'role':'system','content':LEGAL_SYSTEM},{'role':'user','content':f'Phase: {phase}\nObservation:\n{obs}'}]
    return tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
def gen4(prompt,seed):
    inp=tok(prompt,return_tensors='pt').to('mps'); outs=[]
    torch.manual_seed(seed); t=time.time()
    with torch.no_grad():
        for _ in range(4):
            o=model.generate(**inp,max_new_tokens=5,do_sample=True,temperature=0.9,top_p=0.95,pad_token_id=tok.eos_token_id)
            raw=tok.decode(o[0][inp.input_ids.shape[1]:],skip_special_tokens=True).strip(); outs.append(raw)
    return outs,time.time()-t
def main():
    # solvability / parser regression: official interpreter, 12-turn Qwen cap, scripted known solution
    env=AutumnEnv('7WWW9',seed=1,max_inter=20); env.reset(); obs=env.obs; trace=[]
    for raw in ['g','r','d']:
        a,err=parse_action(raw,'interactive' if len(trace)==0 else 'planning_test')
        assert a is not None,(raw,err)
        rew,term,obs=env.step(a); trace.append({'raw':raw,'parsed':a,'reward':rew,'terminal':term})
    scripted={'world':'7WWW9','task':'planning','prefix_actions':['go-to-test','right','down'],'reward':env.reward,'terminal':env.terminal,'steps':env.steps,'within_12_turns':env.steps<=12,'trace':trace,'actions':['g','r','d']}
    # token length check all legal action formats up to 21x21
    acts=['l','r','u','d','n','g','q']+[f'c{chr(97+x)}{chr(97+y)}' for x in (0,5,15,20) for y in (0,5,15,20)]
    lens={a:len(tok(a,add_special_tokens=False).input_ids) for a in acts}; max_len=max(lens.values())
    # 16 groups from two verified-reachable one-action subgoal prefix states (BY4YK / 7WWW9)
    states=[('after_goto_right',['go-to-test','right'],'d'),('after_goto_down',['go-to-test','down'],'r')]
    groups=[]; total_real_actions=0; t0=time.time()
    for gi in range(16):
        name,prefix,needed=states[gi%2]; env=AutumnEnv('7WWW9',seed=1,max_inter=20); obs=env.reset(prefix=prefix); phase=env.phase(); prompt=prompt_for(obs[-6000:],phase)
        raws,secs=gen4(prompt,seed=1000+gi); samples=[]
        for ri,raw in enumerate(raws):
            parsed,err=parse_action(raw,phase); e2=AutumnEnv('7WWW9',seed=1,max_inter=20); e2.reset(prefix=prefix)
            reward=0.0; terminal=False; valid=parsed is not None
            if valid:
                rw,terminal,_=e2.step(parsed); reward=float(rw); total_real_actions+=1
            samples.append({'raw':raw,'parsed':parsed,'valid':valid,'error':err,'reward':reward,'terminal':terminal,'needed_action':needed})
        rs=[s['reward'] for s in samples]; groups.append({'group':gi,'state':name,'prefix':prefix,'needed':needed,'samples':samples,'rewards':rs,'mixed':len(set(rs))>1,'all_equal':len(set(rs))==1,'gen_seconds':round(secs,3)})
    mixed=sum(g['mixed'] for g in groups); allsumm={'groups':16,'samples_per_group':4,'total_generations':64,'mixed_reward_groups':mixed,'all_equal_groups':16-mixed,'mean_reward':sum(s['reward'] for g in groups for s in g['samples'])/64,'valid_action_rate':sum(s['valid'] for g in groups for s in g['samples'])/64,'nonzero_reward_fraction':sum(s['reward']>0 for g in groups for s in g['samples'])/64,'real_actions_attempted':total_real_actions,'wall_s':round(time.time()-t0,2)}
    out={'adapter':'phase57.adapter AutumnEnv','world':'7WWW9','seed':1,'parser':'phase57.adapter.parse_action','max_new_tokens':5,'scripted_solvability':scripted,'max_action_token_length':max_len,'action_token_lengths':lens,'token_limit_ok':max_len<=5,'signal':allsumm,'groups':groups}
    Path('reports/phase57-autumn-shared-adapter/signal_16x4.json').write_text(json.dumps(out,indent=1,default=str)); print(json.dumps({'scripted':scripted,'max_len':max_len,'token_ok':max_len<=5,'signal':allsumm},indent=1)); print('raw_examples',[g['samples'][0]['raw'] for g in groups[:4]])
if __name__=='__main__': main()

import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT))
from environments.worlds36 import make_env
from harness.codex_client import CodexClient
from harness.generic_agent import run_episode
from experiments.run_bridge_36 import eval_model
def load():
 d={}
 for f in ['results/bridge_episodes.jsonl','results/bridge_extended.jsonl']:
  p=ROOT/f
  if p.exists():
   for l in p.read_text().splitlines():
    if l.strip():
     r=json.loads(l)
     if r['env_id'] not in d or len(r.get('history',[]))>len(d[r['env_id']].get('history',[])): d[r['env_id']]=r
 return d
def main():
 m={c['id']:c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
 rows=load(); target='databases-3'; source_map={'transferred_valid':'databases-0','transferred_misleading':'filesystem-1'}
 # Fresh A result from extended run if present
 client=CodexClient(model='gpt-6.3-astra',reasoning='low'); out=[]
 try:
  for cond,src in source_map.items():
   c=m[target]; env=make_env(c); init=rows[src]['code']
   rec=run_episode(env,target,client,max_turns=4,max_actions=32,initial_code=init)
   rec.update(family=c['family'],split=c['split'],seed=c['seed'],condition=cond,source_env=src,model='gpt-6.3-astra',budget_turns=4,budget_actions=32)
   rec['heldout']=eval_model(env,rec['code'],c['seed']+9999,horizon=1000)
   out.append(rec)
   print(cond,src,'->',target,'actions',rec['actions_used'],'bt',rec['backtest'].get('correct'),'/',rec['backtest'].get('total'),'heldout100',round(rec['heldout']['horizons']['100']['accuracy'],2),'firsterr',rec['heldout']['first_error'] and rec['heldout']['first_error']['step'],flush=True)
 finally: client.close()
 (ROOT/'results/transfer_bridge.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in out))
if __name__=='__main__': main()

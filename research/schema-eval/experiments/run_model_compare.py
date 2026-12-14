import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT))
from environments.worlds36 import make_env
from harness.codex_client import CodexClient
from harness.generic_agent import run_episode
from experiments.run_bridge_36 import eval_model
OUT=ROOT/'results'/'model_compare.jsonl'
def main():
 m={c['id']:c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
 ids=['databases-0','filesystem-1']; models=sys.argv[1:] or ['gpt-6.2-sol']
 client=CodexClient(model='gpt-6.2-sol',reasoning='low') if models==['gpt-6.2-sol'] else CodexClient(model=models[0],reasoning='low')
 try:
  for model in models:
   client.model=model
   for eid in ids:
    c=m[eid]; env=make_env(c); rec=run_episode(env,eid,client,max_turns=4,max_actions=32)
    rec.update(family=c['family'],split=c['split'],seed=c['seed'],model=model,budget_turns=4,budget_actions=32)
    rec['heldout']=eval_model(env,rec['code'],c['seed']+9999,horizon=1000)
    with OUT.open('a') as f: f.write(json.dumps(rec)+'\n')
    print(model,eid,'actions',rec['actions_used'],'bt',rec['backtest'].get('correct'),'/',rec['backtest'].get('total'),'heldout100',round(rec['heldout']['horizons']['100']['accuracy'],2),flush=True)
 finally: client.close()
if __name__=='__main__': main()

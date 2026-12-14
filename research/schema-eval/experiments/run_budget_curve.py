import json, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT))
from environments.worlds36 import make_env
from harness.codex_client import CodexClient
from harness.generic_agent import run_episode
from experiments.run_bridge_36 import eval_model
OUT=ROOT/'results'/'budget_curve.jsonl'
def main():
    manifest={c['id']:c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
    ids=['unknown_state_machine-0','filesystem-1','databases-0','software_systems-0','resource_management-1','distributed_workflows-1']
    budgets=[0,5,20]
    client=CodexClient(model='gpt-6.3-astra',reasoning='low')
    try:
      for b in budgets:
        for eid in ids:
          done=False
          if OUT.exists():
            for line in OUT.read_text().splitlines():
              try:
                r=json.loads(line)
                if r['env_id']==eid and r['budget_actions']==b: done=True
              except Exception: pass
          if done: continue
          c=manifest[eid]; env=make_env(c)
          rec=run_episode(env,eid,client,max_turns=(1 if b==0 else 2),max_actions=b)
          rec.update(family=c['family'],split=c['split'],seed=c['seed'],budget_actions=b,budget_turns=(1 if b==0 else 2),model='gpt-6.3-astra')
          rec['heldout']=eval_model(env,rec['code'],c['seed']+9999,horizon=1000)
          with OUT.open('a') as f: f.write(json.dumps(rec)+'\n')
          print('budget',b,eid,'actions',rec['actions_used'],'bt',rec['backtest'].get('correct'),'/',rec['backtest'].get('total'),'heldout100',round(rec['heldout']['horizons']['100']['accuracy'],2),'firsterr',rec['heldout']['first_error'] and rec['heldout']['first_error']['step'],flush=True)
    finally: client.close()
if __name__=='__main__': main()

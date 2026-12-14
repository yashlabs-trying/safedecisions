import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from environments.worlds36 import make_env
from harness.codex_client import CodexClient
from harness.generic_agent import run_episode
from experiments.run_bridge_36 import eval_model
OUT = ROOT/"results"/"bridge_extended.jsonl"
def main():
    manifest = {c['id']: c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
    ids = sys.argv[1:] or ['databases-0','filesystem-1','resource_management-1','distributed_workflows-1']
    client = CodexClient(model='gpt-6.3-astra', reasoning='low')
    try:
        for eid in ids:
            c = manifest[eid]; env = make_env(c)
            rec = run_episode(env, eid, client, max_turns=4, max_actions=32)
            rec.update(family=c['family'], split=c['split'], seed=c['seed'], model='gpt-6.3-astra', budget_turns=4, budget_actions=32)
            rec['heldout'] = eval_model(env, rec['code'], c['seed'] + 9999, horizon=10000)
            with OUT.open('a') as f: f.write(json.dumps(rec)+'\n')
            print(eid, 'actions', rec['actions_used'], 'turns', len(rec['turns']), 'bt', rec['backtest'].get('correct'), '/', rec['backtest'].get('total'),
                  'heldout100', round(rec['heldout']['horizons']['100']['accuracy'],2), 'firsterr', rec['heldout']['first_error'] and rec['heldout']['first_error']['step'], flush=True)
    finally: client.close()
if __name__ == '__main__': main()

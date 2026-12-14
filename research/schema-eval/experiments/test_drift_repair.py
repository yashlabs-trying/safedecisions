"""Test F: hidden actuator-polarity change after model freeze, detection and one-shot repair."""
import json, random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from environments.worlds36 import make_env, replay
from harness.codex_client import CodexClient, parse_json_payload
from harness.generic_agent import run_model, backtest, prompt_turn
from experiments.run_bridge_36 import eval_model

def load_rows():
    rows={}
    for f in ['results/bridge_episodes.jsonl','results/bridge_extended.jsonl']:
        p=ROOT/f
        if p.exists():
            for line in p.read_text().splitlines():
                if line.strip():
                    r=json.loads(line)
                    if r['env_id'] not in rows or len(r.get('history',[]))>len(rows[r['env_id']].get('history',[])): rows[r['env_id']]=r
    return rows

def main():
    manifest={c['id']:c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
    rows=load_rows(); ids=sys.argv[1:] or ['databases-0','filesystem-1','resource_management-1','distributed_workflows-1']
    client=CodexClient(model='gpt-6.3-astra',reasoning='low'); out=[]
    try:
      for eid in ids:
        r=rows[eid]; c=manifest[eid]; actions=r['actions']; initial=r['initial_obs']; history=list(r['history']); oldcode=r['code']
        # Before-drift control on a fresh held-out sequence.
        env0=make_env(c); pre=eval_model(env0, oldcode, c['seed']+7777, horizon=1000)
        # Rebuild live state after recorded history, then secretly remap two actuator labels.
        env=make_env(c); env.state=env._initial()
        for h in history: env.step(h['action'])
        labels=sorted(env.action_to_op)
        # swap two labels whose operations differ (always true for a3..)
        i,j=0,1; env.action_to_op[labels[i]], env.action_to_op[labels[j]]=env.action_to_op[labels[j]], env.action_to_op[labels[i]]
        swapped=(labels[i],labels[j])
        rng=random.Random(c['seed']+8888); policy=[rng.choice(actions) for _ in range(100)]
        before_obs=env.observe(); truth=[]; cur=list(before_obs)
        for a in policy:
            nobs,_,_=env.step(a); truth.append(dict(obs=list(cur),action=a,next_obs=list(nobs))); cur=list(nobs)
        pred=run_model(oldcode, initial, [h['action'] for h in history]+policy, timeout=30)
        ps=pred.get('predictions',[]); det=None; prefix=[]
        for k,tr in enumerate(truth):
            gi=len(history)+k; prefix.append(tr)
            if gi>=len(ps) or list(ps[gi])!=list(tr['next_obs']):
                det=dict(step_after_drift=k+1, action=tr['action'], predicted=(ps[gi] if gi<len(ps) else None), observed=tr['next_obs'],
                         executed_wrong_actions_before_detection=k, wrong_action_executed=k+1, model_error=pred.get('error')); break
        rec=dict(env_id=eid,family=c['family'],split=c['split'],swapped_labels=swapped,pre_drift_heldout100=pre['horizons']['100']['accuracy'],
                 detection=det, detected=det is not None)
        if det:
            hist2=history+prefix; bt=backtest(oldcode,initial,hist2)
            prompt=prompt_turn(eid, initial, hist2[-1]['next_obs'], actions, hist2, oldcode, bt, 99, len(hist2))
            resp=client.run(prompt,timeout=120); rec['repair_ok']=resp.get('ok'); rec['repair_wall']=resp.get('wall'); rec['repair_usage']=resp.get('usage')
            if resp.get('ok'):
                try:
                    payload=parse_json_payload(resp['final']); newcode=payload.get('code') if isinstance(payload.get('code'),str) else oldcode
                    rec['repaired_extended_backtest']=backtest(newcode,initial,hist2)
                    ev=eval_model(env,newcode,c['seed']+19999,horizon=1000)
                    rec['post_repair']=ev; rec['code']=newcode
                except Exception as e: rec['parse_error']=str(e)
        out.append(rec)
        print(eid,'pre100',pre['horizons']['100']['accuracy'],'detected',rec['detected'],'det',det and det['step_after_drift'],
              'rep_bt',None if 'repaired_extended_backtest' not in rec else (rec['repaired_extended_backtest'].get('correct'),rec['repaired_extended_backtest'].get('total')),
              'post100',None if 'post_repair' not in rec else round(rec['post_repair']['horizons']['100']['accuracy'],2),flush=True)
    finally: client.close()
    (ROOT/'results/drift_repair.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in out))
if __name__=='__main__': main()

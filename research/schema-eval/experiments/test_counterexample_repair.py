"""Test C: expose a frozen model to a held-out counterexample, ask for one repair, test generalization."""
import json, random, sys, time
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
                    if r['env_id'] not in rows or len(r.get('history',[]))>len(rows[r['env_id']].get('history',[])):
                        rows[r['env_id']]=r
    return rows

def main():
    manifest={c['id']:c for c in json.load(open(ROOT/'results/environment_manifest.json'))['instances']}
    rows=load_rows()
    ids=sys.argv[1:] or ['software_systems-3','databases-3','unknown_state_machine-3','filesystem-0','resource_management-4','distributed_workflows-3']
    client=CodexClient(model='gpt-6.3-astra',reasoning='low')
    out=[]
    try:
      for eid in ids:
        r=rows[eid]; c=manifest[eid]; env=make_env(c)
        initial=env.observe(); history=list(r['history']); current_code=r['code']; actions=env.actions()
        bt=backtest(current_code, initial, history)
        # Regenerate live truth state after the recorded history.
        env.state=env._initial()
        for h in history:
            env.step(h['action'])
        # Search a continuation from the current state that contradicts the frozen model.
        rng=random.Random(c['seed']+424242)
        seq=[rng.choice(actions) for _ in range(200)]
        before=env.observe(); truth=[]; cur=list(before)
        for a in seq:
            # use a disposable env copy semantics by recording truth from current state
            nobs,_,_=env.step(a); truth.append(dict(obs=list(cur),action=a,next_obs=list(nobs))); cur=list(nobs)
        pred=run_model(current_code, initial, [h['action'] for h in history]+seq, timeout=30)
        p=pred.get('predictions',[])
        extra_prefix=[]; mismatch=None
        for i,tr in enumerate(truth):
            gi=len(history)+i
            if gi>=len(p) or list(p[gi])!=list(tr['next_obs']):
                mismatch=dict(index=gi, action=tr['action'], before=tr['obs'], predicted=(p[gi] if gi<len(p) else None), actual=tr['next_obs'])
                extra_prefix.append(tr); break
            extra_prefix.append(tr)
        if mismatch is None:
            # choose prefix until mismatch? none in 200; use full? skip repair
            res=dict(env_id=eid, family=c['family'], counterexample=None, note='no counterexample found in 200 steps; model matched continuation')
            out.append(res); print(eid,'NO MISMATCH'); continue
        hist2=history+extra_prefix
        # Verify extended history includes mismatch
        bt2=backtest(current_code, initial, hist2)
        prompt=prompt_turn(eid, initial, hist2[-1]['next_obs'], actions, hist2, current_code, bt2, 99, len(hist2))
        resp=client.run(prompt, timeout=120)
        rec=dict(env_id=eid, family=c['family'], split=c['split'], counterexample=mismatch, pre_backtest=dict(correct=bt.get('correct'),total=bt.get('total')),
                 extended_backtest=dict(correct=bt2.get('correct'),total=bt2.get('total')), repair_ok=resp.get('ok'), repair_wall=resp.get('wall'), repair_usage=resp.get('usage'))
        if resp.get('ok'):
            try:
                payload=parse_json_payload(resp['final']); newcode=payload.get('code') if isinstance(payload.get('code'),str) else current_code
                rec['new_code_chars']=len(newcode)
                rec['new_history_backtest']=backtest(newcode, initial, hist2)
                rec['counterexample_backtest']=backtest(newcode, initial, hist2)
                ev=eval_model(env, newcode, c['seed']+19999, horizon=1000)
                rec['generalization']=ev
                rec['code']=newcode
            except Exception as e:
                rec['parse_error']=str(e)
        out.append(rec)
        print(eid,'counterexample step',mismatch['index'],'before_bt',bt.get('correct'),'/',bt.get('total'),'ext_bt',bt2.get('correct'),'/',bt2.get('total'),
              'repair_ok',rec.get('repair_ok'),'new_bt',None if 'new_history_backtest' not in rec else (rec['new_history_backtest'].get('correct'),rec['new_history_backtest'].get('total')),
              'heldout100',None if 'generalization' not in rec else round(rec['generalization']['horizons']['100']['accuracy'],2),flush=True)
    finally:
      client.close()
    (ROOT/'results/counterexample_repair.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in out))
if __name__=='__main__': main()

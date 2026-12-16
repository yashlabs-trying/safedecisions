import json
from pathlib import Path
from collections import Counter
ARMS=("strict_replay_100","top_candidate_84","phase30_adaptive_84_16","seq_phase30_approval_84_16","phase31_claims_phase30_probes_84_16","phase31_full_84_16","phase31_exact_history_84_16")
def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
raw=Path('reports/phase31-action-verification/raw/final'); rows=load(raw/'fresh.jsonl')
out={}
for arm in ARMS:
    aa=[r for r in rows if arm in r.get('arms',{})]
    if not aa: continue
    u={h:{'answered':0,'wrong':0,'tested_answered':0,'tested_wrong':0} for h in ('80','1000')}
    seg={k:{'answered':0,'wrong':0} for k in ('1-10','11-80','81-1000')}
    for r in aa:
        a=r['arms'][arm]
        for h in ('80','1000'):
            t=a.get(f'transfer_{h}',{}).get('untested',{})
            for f in ('answered','wrong','tested_answered','tested_wrong'): u[h][f]+=t.get(f,0)
        for k,v in a.get('transfer_1000',{}).get('segments',{}).items():
            if k in seg: seg[k]['answered']+=v['answered']; seg[k]['wrong']+=v['wrong']
    for h in u: u[h]['error_pct']=round(100*u[h]['wrong']/u[h]['answered'],4) if u[h]['answered'] else None
    for k in seg: seg[k]['error_pct']=round(100*seg[k]['wrong']/seg[k]['answered'],4) if seg[k]['answered'] else None
    # candidate approval categories from verifier_verdict / status and audit
    cats=Counter()
    for r in aa:
        a=r['arms'][arm]; audit=r.get('candidate_audit',{}).get('verdict')
        vv=a.get('verifier_verdict')
        if arm=='phase30_adaptive_84_16': verdict=vv
        elif arm.startswith('phase31_'): verdict=vv
        elif arm=='top_candidate_84': verdict='PROVISIONAL' if a['status']=='PROVISIONAL' else 'UNKNOWN'
        else: verdict='STRICT_'+a['status']
        if verdict in ('PASSED_TESTS','PROVISIONAL','STRICT_PROVISIONAL'):
            cats['approved_'+str(audit)]+=1
        elif verdict=='REFUTED': cats['refuted_'+str(audit)]+=1
        elif verdict=='UNKNOWN' or a['status']=='UNKNOWN': cats['refused_'+str(audit)]+=1
        else: cats['other_'+str(audit)]+=1
    out[arm]={'transfer':u,'segments_1000':seg,'approval_categories':dict(cats),'action_mean':round(sum(r['arms'][arm]['actions_total'] for r in aa)/len(aa),3),'action_max':max(r['arms'][arm]['actions_total'] for r in aa)}
print(json.dumps(out,indent=1))
(outp:=Path('reports/phase31-action-verification/transfer_segments_fresh.json')).write_text(json.dumps(out,indent=1))

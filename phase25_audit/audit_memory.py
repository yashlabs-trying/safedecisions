"""Controlled memory-lifecycle audit: empty, manual-correct, auto-learned, incorrect, partial."""
from __future__ import annotations
import json, os, time, shutil
from pathlib import Path
from phase25 import math_curriculum as MC
from phase25.math_adapter_transfer import collect_transitions, evaluate_model, fit_spatial_difference_model, _write_memory, _world, SCHEMA
from phase24.memory import PersistentMechanismMemory
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True,exist_ok=True)

def run_condition(kind):
    train=MC.training_specs(); hold=MC.holdout_specs()
    path=f'/tmp/p25q_mem_{kind}.json'
    if os.path.exists(path): os.remove(path)
    mem=PersistentMechanismMemory(path,run_id=kind)
    # build memory based on condition
    if kind in ('auto','incorrect','partial'):
        for i,spec in enumerate(train):
            w=_world(spec); labels=list(w.labels()); trs=collect_transitions(w,labels,60,seed=500+i)
            model,info,err=fit_spatial_difference_model(trs,labels,tuple(w.observe_state(w.initial())),spec['id'])
            if model is None: continue
            if kind=='auto':
                ok,acc=evaluate_model(model,w,labels,80,seed=900+i)
                if ok: _write_memory(mem,info,spec['id'])
            elif kind=='incorrect':
                bad=list(info.get('support') or []); bad=['1','v0']  # wrong support
                _write_memory(mem,{'support':bad,'coefficients':[[0,0]]},spec['id'])
            elif kind=='partial':
                good=list(info.get('support') or [])
                part=good[:-1] if len(good)>1 else good
                _write_memory(mem,{'support':part,'coefficients':[[0,0]]},spec['id'])
    # manual correct condition: memory per env is handled inside eval dynamically
    rows=[]; stats=None
    for i,spec in enumerate(hold):
        w=_world(spec); labels=list(w.labels()); trs=collect_transitions(w,labels,60,seed=11+i)
        prior=None; prior_ids=[]
        if kind=='manual_correct':
            m0,info0,err0=fit_spatial_difference_model(trs,labels,tuple(w.observe_state(w.initial())),spec['id']+'_oracle_train',prior_support=None,tolerance=1e-4)
            if info0 and info0.get('support'): prior=info0['support']
        elif kind!='empty':
            got=mem.retrieve(SCHEMA,limit=16); prior_ids=[]
            for p in got:
                mem.challenge(p['id'],spec['id'])
                fam=p.get('family','')
                if fam.startswith('spatial_support::'):
                    prior_ids.append(p['id']); prior=[x for x in fam.split('spatial_support::',1)[1].split('||') if x]
            if prior_ids and kind!='empty':
                prior=[x for x in prior if x] if prior else None
        model,info,err=fit_spatial_difference_model(trs,labels,tuple(w.observe_state(w.initial())),spec['id'],prior_support=prior,tolerance=1e-4)
        used=bool(info.get('prior_support_used')) if info else False
        fallback=False
        if model is None and prior is not None:
            fallback=True
            if mem is not None and prior_ids:
                mem.record_reject(prior_ids[0],spec['id'],reason='prior_failed')
            model,info,err=fit_spatial_difference_model(trs,labels,tuple(w.observe_state(w.initial())),spec['id'],prior_support=None,tolerance=1e-4)
        ok,acc=evaluate_model(model,w,labels,300,seed=1000+i)
        rows.append({'id':spec['id'],'category':spec['category'],'success':ok,'accuracy':acc,'prior_used':used,'fallback':fallback,'fit_error':err})
    if os.path.exists(path):
        try: stats=PersistentMechanismMemory(path,run_id='sum').summary()['stats']
        except Exception: pass
    aff=[r for r in rows if r['category']=='mathematical_dynamic']; mis=[r for r in rows if r['category']=='changed_semantics']
    return {'condition':kind,'n':len(rows),'success':sum(r['success'] for r in rows),'affine_success':sum(r['success'] for r in aff),'affine_n':len(aff),
            'changed_success':sum(r['success'] for r in mis),'changed_n':len(mis),'prior_used':sum(r['prior_used'] for r in rows),
            'fallback_count':sum(r['fallback'] for r in rows),'memory_stats':stats,'rows':rows}
def main():
    out={'conditions':[]}
    for kind in ['empty','manual_correct','auto','incorrect','partial']:
        r=run_condition(kind); out['conditions'].append(r); print(kind,{k:r[k] for k in ['success','affine_success','changed_success','prior_used','fallback_count','memory_stats']},flush=True)
    # engine-level math curriculum timeout analysis
    mc=json.load(open('reports/phase25-unified-mathematical-engine/raw/math_curriculum_results.json'))
    tr=mc.get('training_records',[])
    out['math_curriculum_timeouts']={'total':len(tr),'timeouts':sum(1 for r in tr if r.get('timed_out')),'errors':sum(1 for r in tr if r.get('error')),
        'spatial_fit_success':sum(1 for r in tr if r.get('fit_success')),'memory_written':sum(1 for r in tr if r.get('math_memory_written')),
        'note':'Timeouts occur before post-fit memory write; memory hooks are after super.run(), so timed-out constructions never reach memory lifecycle.'}
    (OUT/'memory_lifecycle_audit.json').write_text(json.dumps(out,indent=1,default=str))
    print('wrote memory audit')
if __name__=='__main__': main()

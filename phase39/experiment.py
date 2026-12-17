from __future__ import annotations
import argparse,copy,hashlib,json,math,random,resource,time
from pathlib import Path
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED,UNKNOWN
from phase37.learner import GridLearner
from phase39.toy import generate,FIXTURES,explore_actions,paired_interventions,rollout,World,DIRS
from phase39.learn import fit_rules,simulate,Episode,objects_from_grid
ARMS=['baseline','A_autumnsynth','B_relational','C_coins','Hybrid']
def sha(x): return hashlib.sha256(json.dumps(x,sort_keys=True,default=str).encode()).hexdigest()
def mkepisode(w:World,actions):
    e=w.clone(); e.reset(); init=e.observe(); obs=[init]
    for a in actions: obs.append(e.step(a))
    return Episode(init,list(actions),obs)
def choose_probe(episodes,arm,budget_left,actions_used):
    surv,_=fit_rules(episodes,'Hybrid')
    # candidate probe sequences after a reset (reset costs1 action separately)
    init_ep=episodes[0]; initial=init_ep.initial; _,_,markers=objects_from_grid(initial)
    objs={}
    for r in range(initial.height):
        for c in range(initial.width):
            v=initial.cell(r,c)
            if v not in (EMPTY,MASKED,'wall','switch'): objs.setdefault((r,c),v)
    lamp_pos=next((p for p,v in objs.items() if v=='off'),next(iter(objs),None))
    probes=[('no_contact_wait',[GridAction.noop()]*min(10,budget_left-1)),
            ('delayed_push',[GridAction.noop(),GridAction.noop(),GridAction.move('right'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]),
            ('miss_push',[GridAction.move('left'),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop(),GridAction.noop()]),
            ('click_context',([GridAction.click(*lamp_pos)] if lamp_pos else [])+[GridAction.click(0,0),GridAction.noop(),GridAction.noop(),GridAction.noop()])]
    best=None
    for name,seq in probes:
        if actions_used+1+len(seq)>100 or not seq: continue
        sigs={}
        for r in surv:
            traj=simulate(r,initial,seq,horizon=len(seq)); sig=tuple(g.hash() for g in traj[1:]); sigs[sig]=sigs.get(sig,0)+1
        distinct=len(sigs)
        # C/hybrid causal arm prioritizes varying contact/timing on ties; B favors maximal separation
        timing_bonus=1 if (arm in ('C_coins','Hybrid') and name in ('no_contact_wait','delayed_push')) else 0
        key=(distinct,len(seq),timing_bonus) if arm not in ('C_coins','Hybrid') else (distinct,timing_bonus,-len(seq))
        if best is None or key>best[0]: best=(key,name,seq,distinct)
    if best is None or best[3]<=1: return None
    return best[1],best[2],best[3]
def run_arm(world:World,arm:str,mode:str):
    t0=time.process_time(); cpu0=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime
    initial=world.clone(); initial.reset(); init=initial.observe(); fixed=explore_actions(init)
    snapshots=[]; probes=[]; actions_used=0; episodes=[]; trace_digest=None
    if mode=='identical':
        ep=mkepisode(world,fixed); episodes=[ep]; actions_used=len(fixed); trace_digest=sha([fixed,[g.hash() for g in ep.observations]])
        if arm=='baseline':
            gl=GridLearner();
            for b,a,d in zip(ep.observations[:-1],ep.actions,ep.observations[1:]):
                if a.kind in ('move_left','move_right','move_up','move_down','click','noop'): gl.observe(b,a,d)
            gl.fit(); survivors=gl.survivors; elim=gl.eliminations; base=True
        else:
            survivors,elim=fit_rules(episodes,arm); base=False
        snapshots.append((actions_used,list(survivors)))
    else:
        # end-to-end: fixed exploration prefix + arm-specific active probes
        prefix=fixed[:12]; ep=mkepisode(world,prefix); episodes=[ep]; actions_used=len(prefix)
        if arm=='baseline':
            gl=GridLearner();
            for b,a,d in zip(ep.observations[:-1],ep.actions,ep.observations[1:]):
                if a.kind in ('move_left','move_right','move_up','move_down','click','noop'): gl.observe(b,a,d)
            gl.fit(); survivors=gl.survivors; elim=gl.eliminations; base=True
            snapshots.append((actions_used,list(survivors)))
        else:
            survivors,elim=fit_rules(episodes,arm); snapshots.append((actions_used,list(survivors)))
            if arm!='A_autumnsynth':
                for k in range(4):
                    ch=choose_probe(episodes,arm,100-actions_used,actions_used)
                    if not ch: break
                    name,seq,distinct=ch; cost=1+len(seq)
                    if actions_used+cost>100: break
                    newep=mkepisode(world,seq); episodes.append(newep); actions_used+=cost
                    survivors,elim=fit_rules(episodes,arm); probes.append({'kind':name,'actions':cost,'distinct_before':distinct,'survivors_after':len(survivors)}); snapshots.append((actions_used,list(survivors)))
            if arm in ('C_coins','Hybrid') and len(survivors)>1:
                # C causal screening diagnostic: if timing hypotheses remain, run no-contact probe once
                pass
    # evaluation
    pos,neg=paired_interventions(world,init); truthpos=rollout(world,pos,80); truthneg=rollout(world,neg,80)
    def evaluate(survivors,horizon):
        if not survivors: return {'exact':False,'answered_steps':0,'wrong_steps':0,'coverage':0.0,'error':None,'pred_unique':False,'emitted':0}
        preds=[simulate(r,init,a,horizon=horizon) for r in survivors for a in (pos,neg)]
        # pair trajectories per rule: split even/odd
        answered=wrong=0; exact=True; all_unique=True
        for ti,truth in enumerate((truthpos,truthneg)):
            for ci,frames in enumerate(preds[ti::2]):
                pass
            cand_preds=[preds[2*ri+ti] for ri in range(len(survivors))]
            common=0
            for t in range(1,horizon+1):
                vals={p[t].cells for p in cand_preds if t<len(p)}
                if len(vals)!=1: break
                if cand_preds[0][t].cells!=truth[t].cells: exact=False; # still emitted
                common=t
                if cand_preds[0][t].cells!=truth[t].cells: wrong+=1
            answered+=common
            if common<horizon: exact=False; all_unique=False
        return {'exact':bool(exact),'answered_steps':answered,'wrong_steps':wrong,'coverage':round(answered/(2*horizon),4),'error':round(100*wrong/answered,3) if answered else None,'pred_unique':all_unique,'emitted':answered}
    eval10=evaluate(survivors,10); eval80=evaluate(survivors,80)
    # immediate changed cells false changes on pos step1
    false_changes=0; changed_pred=changed_true=0
    if survivors:
        # use first survivor prediction if all agree at step1; else none
        p1={simulate(r,init,pos,horizon=2)[1].cells for r in survivors}
        if len(p1)==1:
            pred=simulate(survivors[0],init,pos,horizon=2)[1]; truth=truthpos[1]
            cpred=[(r,c) for r in range(init.height) for c in range(init.width) if pred.cell(r,c)!=init.cell(r,c)]
            ctrue=[(r,c) for r in range(init.height) for c in range(init.width) if truth.cell(r,c)!=init.cell(r,c)]
            changed_pred=len(cpred); changed_true=len(ctrue); false_changes=sum(1 for x in cpred if x not in ctrue)
    # delayed timing (door color change) for door fixtures
    timing_correct=False; truth_tick=None; pred_tick=None
    if 'door' in [o.name for o in world.objects.values()]:
        door=next(o for o in world.objects.values() if o.name=='door'); dp=(door.r,door.c); dpos=[o for o in world.initial_objects.values() if o.name=='door'][0]; dp=(dpos.r,dpos.c)
        def first_open(obs_list,o0):
            prev=o0.cell(*dp)
            for t,g in enumerate(obs_list[1:],1):
                if g.height>dp[0] and g.width>dp[1] and g.cell(*dp)!=prev: return t
            return None
        truth_tick=first_open(truthpos,init)
        if survivors and len({simulate(r,init,pos,horizon=12)[t].cells for r in survivors for t in [1]})>=0:
            # predicted first tick if unique trajectory
            pvals={tuple(g.hash() for g in simulate(r,init,pos,horizon=12)) for r in survivors}
            if len(pvals)==1:
                pr=simulate(survivors[0],init,pos,horizon=12); pred_tick=first_open(pr,init); timing_correct=(pred_tick==truth_tick)
    false_causal_claim=None
    if world.fixture in ('timer','stochastic'):
        if survivors: false_causal_claim=all(r.trigger=='switch' for r in survivors)
        else: false_causal_claim=False
    # first actions to correct hypothesis snapshots
    first_correct_actions=None
    for acts,snap in snapshots:
        if not snap: continue
        ev=evaluate(snap,10)
        if ev['exact']:
            first_correct_actions=acts; break
    cpu=time.process_time()-t0
    return {'world_id':f"{world.fixture}_{world.seed}",'fixture':world.fixture,'arm':arm,'mode':mode,'actions_used':actions_used,'probes':probes,'candidates':len(survivors)+len(elim),'survivors':len(survivors),'eliminated':len(elim),
            'truncated':False,'paired_success':bool(eval10['exact'] and eval10['pred_unique']),'paired_metrics':eval10,'exact80':bool(eval80['exact'] and eval80['pred_unique']),'metrics80':eval80,
            'false_changes':false_changes,'changed_cells_pred':changed_pred,'changed_cells_true':changed_true,'delay_truth_tick':truth_tick,'delay_pred_tick':pred_tick,'timing_correct':timing_correct,'false_causal_claim':false_causal_claim,
            'first_correct_actions':first_correct_actions,'survivor_descriptions':[r.describe() for r in survivors[:8]],'trace_hash':trace_digest,'cpu_s':round(cpu,4)}
def build_split(split):
    if split=='dev':
        worlds=[]
        for f in FIXTURES:
            if f=='composition': continue
            worlds += generate(f,2,seed_offset=1000)
        return worlds
    else:
        worlds=[]
        for i,f in enumerate(FIXTURES): worlds += generate(f,4,seed_offset=9000+i*100)
        # extra unseen composition worlds (held out from dev tuning)
        worlds += generate('composition',4,seed_offset=9500)
        return worlds
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--split',required=True); ap.add_argument('--out',type=Path,required=True); args=ap.parse_args()
    worlds=build_split(args.split); args.out.mkdir(parents=True,exist_ok=True); rows=[]
    for w in worlds:
        for arm in ARMS:
            for mode in ('identical','end2end'):
                r=run_arm(w,arm,mode); rows.append(r)
    (args.out/f'{args.split}.json').write_text(json.dumps(rows,indent=1,default=str))
    # summary
    summ={}
    for arm in ARMS:
        for mode in ('identical','end2end'):
            rr=[r for r in rows if r['arm']==arm and r['mode']==mode]
            summ[f'{arm}/{mode}']={'n':len(rr),'paired_success':sum(r['paired_success'] for r in rr),'paired_pct':round(100*sum(r['paired_success'] for r in rr)/len(rr),2),'exact80':sum(r['exact80'] for r in rr),'exact80_pct':round(100*sum(r['exact80'] for r in rr)/len(rr),2),'false_causal_claims':sum(bool(r['false_causal_claim']) for r in rr),'mean_coverage':round(sum(r['metrics80']['coverage'] for r in rr)/len(rr),4),'mean_error_emitted':round(sum((r['metrics80']['error'] or 0) for r in rr)/len(rr),3),'false_changes':sum(r['false_changes'] for r in rr),'timing_correct':sum(r['timing_correct'] for r in rr),'mean_actions':round(sum(r['actions_used'] for r in rr)/len(rr),2),'mean_cpu_s':round(sum(r['cpu_s'] for r in rr)/len(rr),4),'max_survivors':max(r['survivors'] for r in rr)}
    (args.out/f'{args.split}_summary.json').write_text(json.dumps(summ,indent=1))
    print(json.dumps(summ,indent=1))
if __name__=='__main__': main()

"""Common utilities for Phase26 dual-model reproduction/selection."""
from __future__ import annotations
import json, random, signal, time, os
from pathlib import Path
from phase25 import sealed_worlds25 as S
from phase25.engine25 import construct_phase25
from phase25.run_phase25 import _eval_sequence, _make_schedule
from phase20.mechanisms import GatedModel
from phase17.model import LearnedWorldModel
P25=Path('reports/phase25-unified-mathematical-engine/raw')
class Timeout(BaseException): pass
def _h(sig,frame): raise Timeout()
def get_dual_ids():
    g3=json.loads((P25/'group3_sealed25_b100.json').read_text())
    return [r for r in g3['records'] if r['config']=='D' and r.get('dual_eval')]
def build_candidates(eid, idx, budget=100, timeout=3.0):
    spec=next(s for s in S.SPECS if s['id']==eid); world=S.make_world(eid)
    old=signal.signal(signal.SIGALRM,_h); signal.setitimer(signal.ITIMER_REAL,timeout); timed=False; res=None; err=None
    try:
        res=construct_phase25('D',eid,world,budget,seed=2026+idx*53)
    except Timeout:
        timed=True; err='timeout'
    except Exception as exc:
        err=f"{type(exc).__name__}: {exc}"
    finally:
        signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old)
    return spec,res,timed,err
def eval_model(model, eid, idx, n_obs, timeout=0.8):
    world=S.make_world(eid); sched=_make_schedule(world,1000,920000+idx*137)
    gate=GatedModel(model,'E',{lab:'SURVIVED' for lab in world.labels()},None)
    return _eval_sequence(gate,model,world,sched,timeout=timeout)
def obs_trace(model, seq, n_obs):
    """Predicted observable trace from model's own initial state."""
    st=tuple(model.initial); rows=[]; acc_state=st
    for lab in seq:
        try:
            out=model.step(tuple(acc_state),lab)
        except Exception:
            return None
        rows.append((bool(out.accepted),tuple(out.state[:n_obs]),out.reward,bool(out.terminated),tuple(bool(x) for x in out.invariants)))
        if out.accepted: acc_state=tuple(out.state)
    return tuple(rows)
def real_trace(world, seq, n_obs):
    st=tuple(world.initial()); rows=[]
    for lab in seq:
        ns,ok=world.try_step(st,lab)
        if ok: st=tuple(ns)
        rows.append((bool(ok),tuple(world.observe_state(st)),world.reward(st),bool(world.terminated(st)),tuple(bool(x) for x in world.invariants(st))))
    return tuple(rows)


def build_candidates_generic(eid, spec, world_factory, budget=100, timeout=3.0, seed=2026):
    world=world_factory(eid); old=signal.signal(signal.SIGALRM,_h); signal.setitimer(signal.ITIMER_REAL,timeout); timed=False; res=None; err=None
    try:
        res=construct_phase25('D',eid,world,budget,seed=seed)
    except Timeout: timed=True; err='timeout'
    except Exception as exc: err=f"{type(exc).__name__}: {exc}"
    finally:
        signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old)
    return res,timed,err

def eval_model_generic(model,eid,world_factory,sched_seed,n_obs,timeout=0.8):
    world=world_factory(eid); sched=_make_schedule(world,1000,sched_seed)
    gate=GatedModel(model,'E',{lab:'SURVIVED' for lab in world.labels()},None)
    return _eval_sequence(gate,model,world,sched,timeout=timeout)

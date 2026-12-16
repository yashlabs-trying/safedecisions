"""Hypothesis search-space scaling and timeout/profile diagnostics."""
from __future__ import annotations
import json, time, signal, traceback, cProfile, pstats, io, sys
from pathlib import Path
from collections import Counter
from phase25.hypotheses25 import generate_hypotheses25
from phase24.hypotheses24 import generate_hypotheses24
from phase24 import sealed_worlds24 as Q
from phase25 import sealed_worlds25 as S
from phase25.engine25 import construct_phase25
from phase24.engine24 import construct_phase24
OUT=Path('reports/phase25-fundamental-audit/raw'); OUT.mkdir(parents=True,exist_ok=True)
class Timeout(BaseException): pass
def _h(sig,frame): raise Timeout()

def gen_scaling():
    rows=[]
    for n in (2,3,4,5):
        labels=[f'a{i}' for i in range(n)]
        t0=time.perf_counter()
        h24=generate_hypotheses24(labels,include_psr=True,include_extra=True)
        t24=time.perf_counter()-t0
        t0=time.perf_counter()
        h25=generate_hypotheses25(labels,include_psr=True,include_hybrid=True,include_extended_params=True,include_residual_last2=True)
        t25=time.perf_counter()-t0
        names25=[h.name for h in h25]
        fam=Counter(h.family for h in h25)
        # position of structurally relevant families
        rows.append({"n_actions":n,"n_hypotheses_phase24":len(h24),"n_hypotheses_phase25":len(h25),
                     "unique_names":len(set(names25)),"duplicate_names":len(names25)-len(set(names25)),
                     "gen_seconds_phase24":round(t24,4),"gen_seconds_phase25":round(t25,4),
                     "top_families":dict(fam.most_common(10)),
                     "hybrid_count":sum(v for k,v in fam.items() if k in ('guarded_flag_counter','counter_pair_independent','counter_pair_coupled','guarded_two_flags')),
                     "complexity_mean":round(sum(h.complexity for h in h25)/max(1,len(h25)),2),
                     "complexity_max":max((h.complexity for h in h25),default=0)})
        # rank/position of families if present
        for famname in ('counter_inc_reset','mode_cycle','delay_timer','guarded_flag_counter','counter_pair_coupled'):
            idx=[i for i,h in enumerate(h25) if h.family==famname]
            rows[-1][f"first_index_{famname}"]=idx[0] if idx else None
    return rows

def raw_search_stats():
    g1=json.load(open('reports/phase25-unified-mathematical-engine/raw/group1_phase24_b100.json'))
    g3=json.load(open('reports/phase25-unified-mathematical-engine/raw/group3_sealed25_b100.json'))
    out={}
    for label,data in [('group1',g1),('group3',g3)]:
        for cfg in ('A','D','E','I'):
            rs=[r for r in data['records'] if r['config']==cfg]
            outs=Counter(); fams=Counter(); gens=[]; attempt_tot=0
            for r in rs:
                outs.update(r.get('hypothesis_attempt_outcomes',{})); fams.update(r.get('hypothesis_family_attempts',{}))
                if r.get('hypotheses_generated'): gens.append(r['hypotheses_generated'])
                attempt_tot+=r.get('hypothesis_attempt_count_total',0) or 0
            out[f"{label}_{cfg}"]={"n":len(rs),"mean_hypotheses_generated":round(sum(gens)/max(1,len(gens)),1) if gens else None,
                "envs_with_generated":len(gens),"mean_attempts_env":round(attempt_tot/max(1,len(rs)),2),
                "attempt_outcomes":dict(outs),"top_attempted_families":dict(fams.most_common(10)),
                "timeouts":sum(1 for r in rs if r.get('timed_out'))}
    return out

def timeout_stack(kind,eid,cfg,budget,timeout):
    mod=Q if kind=='p24' else S
    spec=next(s for s in mod.SPECS if s['id']==eid)
    world=(Q.make_world if kind=='p24' else S.make_world)(eid)
    captured={}
    def handler(sig,frame):
        captured['stack']=traceback.format_stack(frame)
        raise Timeout()
    old=signal.signal(signal.SIGALRM,handler); signal.setitimer(signal.ITIMER_REAL,timeout)
    t0=time.perf_counter(); err=None
    try:
        if kind=='p24':
            construct_phase24(cfg,eid,world,budget,seed=2026)
        else:
            construct_phase25(cfg,eid,world,budget,seed=2026)
    except Timeout:
        err='timeout'
    except Exception as exc:
        err=f"{type(exc).__name__}: {exc}"; captured['stack']=traceback.format_exc().splitlines()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old)
    wall=time.perf_counter()-t0
    return {"id":eid,"config":cfg,"budget":budget,"timeout_s":timeout,"wall":round(wall,3),"result":err,
            "stack_top":captured.get('stack',[])[-8:]}

def profile_env(kind,eid,cfg,budget,timeout=3):
    mod=Q if kind=='p24' else S
    world=(Q.make_world if kind=='p24' else S.make_world)(eid)
    pr=cProfile.Profile(); pr.enable(); t0=time.perf_counter()
    old=signal.signal(signal.SIGALRM,lambda s,f:(_ for _ in ()).throw(Timeout()))
    signal.setitimer(signal.ITIMER_REAL,timeout)
    try:
        (construct_phase24 if kind=='p24' else construct_phase25)(cfg,eid,world,budget,seed=2026)
    except BaseException as exc:
        pass
    finally:
        signal.setitimer(signal.ITIMER_REAL,0); signal.signal(signal.SIGALRM,old)
    pr.disable(); wall=time.perf_counter()-t0
    s=io.StringIO(); pstats.Stats(pr,stream=s).sort_stats('cumtime').print_stats(18)
    return {"id":eid,"config":cfg,"wall":round(wall,3),"profile_top":s.getvalue()}

def main():
    out={"hypothesis_generator_scaling":gen_scaling(),"raw_search_stats":raw_search_stats()}
    # find sample timeout envs from raw
    g3=json.load(open('reports/phase25-unified-mathematical-engine/raw/group3_sealed25_b100.json'))
    to=[r for r in g3['records'] if r['config']=='A' and r['timed_out']]
    samples=[]
    for r in to[:2]:
        samples.append(timeout_stack('p25',r['id'],'A',100,3.0))
    # historical timed-out E env
    samples.append(timeout_stack('p24','p24_hidden_counter_gate_v2_dev','E',100,2.5))
    out['timeout_stacks']=samples
    # profile representative successful math D, and irregular timeout A
    profs=[profile_env('p25','p25_math_affine2_1','D',100,2.0)]
    if to: profs.append(profile_env('p25',to[0]['id'],'A',100,2.0))
    out['profiles']=profs
    (OUT/'search_profile_audit.json').write_text(json.dumps(out,indent=1,default=str))
    print(json.dumps({k:out[k] for k in ['hypothesis_generator_scaling']},indent=1)[:2500])
    print('timeout samples',[(s['id'],s['wall'],s['result'],(s['stack_top'][-1] if s['stack_top'] else None)) for s in samples])
    print('profile files written')
if __name__=='__main__': main()

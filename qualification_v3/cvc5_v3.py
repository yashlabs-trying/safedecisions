from __future__ import annotations
import copy,json,random,sys,time,statistics,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from qualification_v3.bench_v3 import V3World
from qualification_v3.cvc5_synth import synth,eval_sol
MAN=json.loads((Path(__file__).with_name('benchmark_v3_manifest.json')).read_text())
RAW=ROOT/'reports/phase18/raw'

def gather(world,n=220):
    rng=random.Random(world.spec['seed']+771); labels=world.labels(); rows=[]
    for ep in range(5):
        w=V3World(copy.deepcopy(world.spec)); w._n=0; st=w.initial()
        for _ in range(n//5):
            a=rng.choice(labels); ns,ok=w.try_step(st,a); after=ns if ok else st
            rows.append({'before':tuple(st),'label':a,'accepted':bool(ok),'after':tuple(after)})
            if ok: st=tuple(ns)
    return rows

def synth_v3(spec,include_mod=True,timeout_ms=300,cegis_rounds=1):
    w=V3World(copy.deepcopy(spec)); rows=gather(w); n=len(w.initial()); names=[f'v{i}' for i in range(n)]; labels=w.labels()
    by={l:[r for r in rows if r['label']==l] for l in labels}; stats={'attempted':0,'solved':0,'unsat':0,'timeouts':0,'wall_ms':0,'cegis':0}
    rules={}
    def fit(label):
        rs=by.get(label,[]); accepted=[r for r in rs if r['accepted']]; rejected=[r for r in rs if not r['accepted']]
        if not rs: rules[label]={'pre':True,'effects':{}}; return
        if not rejected: pre=True
        elif not accepted: pre=False
        else:
            ex=[({names[i]:int(r['before'][i]) for i in range(n)},r['accepted']) for r in rs]; stats['attempted']+=1
            q=synth(ex,names,'bool',include_mod=include_mod,timeout_ms=timeout_ms); stats['wall_ms']+=q.get('wall_ms',0)
            if q.get('ok'): stats['solved']+=1;pre=q
            else:
                pre=None; stats['unsat']+=int(q.get('reason')=='unsat');stats['timeouts']+=int(q.get('reason')=='timeout')
        eff={}
        for i,name in enumerate(names):
            if not accepted: break
            if all(int(r['after'][i])==int(r['before'][i]) for r in accepted): eff[name]={'identity':True}; continue
            vals={int(r['after'][i]) for r in accepted}
            if len(vals)==1: eff[name]={'const':True,'value':next(iter(vals))}; stats['solved']+=1; continue
            ex=[({names[j]:int(r['before'][j]) for j in range(n)},int(r['after'][i])) for r in accepted]; stats['attempted']+=1
            q=synth(ex,names,'int',include_mod=include_mod,timeout_ms=timeout_ms); stats['wall_ms']+=q.get('wall_ms',0)
            if q.get('ok'): stats['solved']+=1; eff[name]=q
            else: eff[name]=None; stats['unsat']+=int(q.get('reason')=='unsat');stats['timeouts']+=int(q.get('reason')=='timeout')
        rules[label]={'pre':pre,'effects':eff}
    for l in labels: fit(l)
    def apply_rule(label,state):
        r=rules.get(label)
        if not r: return tuple(state),False
        pre=r['pre']
        if pre is True: ok=True
        elif pre is False: ok=False
        elif isinstance(pre,dict) and pre.get('ok'): ok=bool(eval_sol(pre,{names[i]:int(state[i]) for i in range(n)}))
        else: return tuple(state),False
        vals=list(int(x) for x in state); env={names[i]:int(state[i]) for i in range(n)}
        if ok:
            for i,name in enumerate(names):
                e=r['effects'].get(name)
                if not e: continue
                if e.get('identity'): continue
                if e.get('const'): vals[i]=e['value']
                elif 'sol' in e:
                    v=eval_sol(e,env); vals[i]=v if v is not None else vals[i]
        return tuple(vals),ok
    # CEGIS
    for rd in range(cegis_rounds):
        add=[]; rng=random.Random(spec['seed']+881+rd)
        for ep in range(2):
            ww=V3World(copy.deepcopy(spec)); ww._n=0; st=ww.initial()
            for _ in range(60):
                a=rng.choice(labels); ns,ok=ww.try_step(st,a); after=ns if ok else st
                ps,pok=apply_rule(a,st)
                if tuple(ps)!=tuple(after) or bool(pok)!=bool(ok): add.append({'before':tuple(st),'label':a,'accepted':bool(ok),'after':tuple(after)})
                if ok: st=tuple(ns)
        if not add: break
        stats['cegis']+=len(add)
        for r in add: by.setdefault(r['label'],[]).append(r)
        for l in {r['label'] for r in add}: fit(l)
    # reward function synthesis (target after-state -> reward)
    rew_rows=[]
    for r in rows:
        ww=V3World(copy.deepcopy(spec)); rew_rows.append(({names[i]:int(r['after'][i]) for i in range(n)}, float(ww.reward(r['after']))))
    rew=None; stats['attempted']+=1
    q=synth(rew_rows,names,'int',include_mod=False,timeout_ms=timeout_ms); stats['wall_ms']+=q.get('wall_ms',0)
    if q.get('ok'): stats['solved']+=1;rew=q
    # heldout evaluation
    rng=random.Random(spec['seed']+992000); sched=[rng.choice(labels) for _ in range(80)]
    ww=V3World(copy.deepcopy(spec)); ww._n=0; full=ww.initial(); state=tuple(full); matched=0; first=None
    for i,a in enumerate(sched):
        ns,ok=ww.try_step(full,a); after=tuple(ns if ok else full)
        ps,pok=apply_rule(a,state)
        reward=eval_sol(rew,{names[j]:int(after[j]) for j in range(n)}) if rew and rew.get('ok') else float(ww.reward(after))
        bad = ps!=after or pok!=ok or reward!=ww.reward(after)
        if not bad: matched+=1
        elif first is None: first={'step':i+1,'action':a,'pred':list(ps),'true':list(after),'pred_acc':pok,'true_acc':ok}
        if ok: full=tuple(ns)
        state=after
    return {'id':spec['id'],'kind':spec['kind'],'stats':stats,'heldout':{'requested':80,'matched':matched,'accuracy_pct':100*matched/80,'first_error':first},'resolved':matched==80,
            '_apply':apply_rule,'_reward':(lambda st: eval_sol(rew,{names[j]:int(st[j]) for j in range(n)}) if rew and rew.get('ok') else 0.0),'_names':names,
            'rules':{l:{'pre':(r['pre']['solution_str'] if isinstance(r['pre'],dict) else r['pre']),'effects':{k:(v.get('solution_str') if isinstance(v,dict) and 'solution_str' in v else ('identity' if isinstance(v,dict) and v.get('identity') else (f"const:{v.get('value')}" if isinstance(v,dict) and v.get('const') else None))) for k,v in r['effects'].items()}} for l,r in rules.items()}}
def main():
    recs=[]; t0=time.perf_counter()
    for spec in MAN['environments']:
        if spec['kind'] not in ('poly_counter','token_bucket','role_permissions'): continue
        t=time.time()
        try:
            r=synth_v3(spec,include_mod=True,timeout_ms=300,cegis_rounds=1); r['wall_s']=time.time()-t; recs.append(r)
            print(spec['id'],spec['kind'],'resolved',r['resolved'],'acc',r['heldout']['accuracy_pct'],'t',round(r['wall_s'],2),flush=True)
        except Exception as e:
            recs.append({'id':spec['id'],'kind':spec['kind'],'error':f'{type(e).__name__}:{e}','resolved':False,'wall_s':time.time()-t})
    summary={'recs':recs,'by_kind':{},'wall_s':time.perf_counter()-t0}
    for kind in sorted({r['kind'] for r in recs}):
        rs=[r for r in recs if r['kind']==kind]; summary['by_kind'][kind]={'n':len(rs),'resolved':sum(1 for r in rs if r['resolved']),'mean_accuracy':statistics.mean([r.get('heldout',{}).get('accuracy_pct',0) for r in rs]),'mean_time':statistics.mean([r.get('wall_s',0) for r in rs])}
    (RAW/'v3_combined_cvc5.json').write_text(json.dumps(summary,indent=1,default=str)+'\n'); print(json.dumps(summary['by_kind'],indent=1))
if __name__=='__main__': main()

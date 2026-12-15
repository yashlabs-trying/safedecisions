from __future__ import annotations
import copy,json,random,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'audit'))
from phase19_lib import *
from phase17.engine import NativeDriver
DRIVER='/Users/harshvardhansinghshekhawat/phase17-qualification/target/release/examples/phase17_driver'

def valid_schedule(spec,n,seed):
    rng=random.Random(seed); w=V2World(copy.deepcopy(spec)); full=w.initial_full(); labels=w.labels(); out=[]; rows=[]
    for _ in range(n):
        chosen=None; ns=None
        cand=labels[:]; rng.shuffle(cand)
        for a in cand:
            nn,ok=w.step(full,a)
            if ok:
                chosen=a; ns=nn; break
        if chosen is None: break
        full=tuple(ns); out.append(chosen)
        obs=tuple(w.observe(full))
        rows.append({'action':chosen,'state':list(obs),'reward':w.reward(full),'terminated':bool(w.terminated(full)),'invariants':list(w.invariants(full))})
    return out,rows

def mod_spec(sp):
    p=sp['params']; mod=p['mod']; mod2=p['mod2']; init=p['initial_full']; labels=p['labels']
    acts=[]
    for l in labels:
        if l.startswith(p['adv_prefix']):
            k=int(l.split('_')[-1]); acts.append({'name':l,'effects':[{'target':'v0','value':f'(v0 + {k}) % {mod}'},{'target':'v1','value':f'(v1 + 1) % {mod2}'}]})
        elif l==p['reset_label']:
            acts.append({'name':l,'pre':['v0 != 0'],'effects':[{'target':'v0','value':'0'}]})
        elif l==p['swap_label']:
            acts.append({'name':l,'pre':['v0 != v1'],'effects':[{'target':'v0','value':'v1'},{'target':'v1','value':'v0'}]})
    return {'name':sp['id'],'version':1,'variables':[{'name':'v0','kind':'state','type':'int','default':init[0]},{'name':'v1','kind':'state','type':'int','default':init[1]}],
            'actions':acts,'reward':'v0','invariants':[f'v0 >= 0 && v0 < {mod} && v1 >= 0 && v1 < {mod2}'],'terminations':['false'],'horizon':1000}

def coupled_spec(sp):
    p=sp['params']; rn=p['rename']; init=p['initial_full']; cap=p['cap']; rcap=p['res_cap']
    acts=[
      {'name':rn['inc_x'],'pre':['v2 > 0'],'effects':[{'target':'v0','value':'v0 + 1'},{'target':'v2','value':'v2 - 1'}]},
      {'name':rn['inc_y'],'pre':['v2 > 0 && v1 < '+str(cap)],'effects':[{'target':'v1','value':'v1 + 1'},{'target':'v2','value':'v2 - 1'}]},
      {'name':rn['refill'],'effects':[{'target':'v2','value':f'if v2 + 2 > {rcap} then {rcap} else v2 + 2'}]},
      {'name':rn['transfer'],'pre':['v0 > 0 && v1 < '+str(cap)+' && v4 == 1'],'effects':[{'target':'v0','value':'v0 - 1'},{'target':'v1','value':'v1 + 1'}]},
      {'name':rn['toggle_active'],'effects':[{'target':'v4','value':'1 - v4'}]},
      {'name':rn['drain_x'],'pre':['v0 > 0'],'effects':[{'target':'v0','value':'v0 - 1'}]},
    ]
    return {'name':sp['id'],'version':1,'variables':[
        {'name':'v0','kind':'state','type':'int','default':init[0]},{'name':'v1','kind':'state','type':'int','default':init[1]},
        {'name':'v2','kind':'state','type':'int','default':init[2]},{'name':'v3','kind':'derived','type':'int','default':init[3]},
        {'name':'v4','kind':'state','type':'int','default':init[4]}],
        'rules':[{'target':'v3','expr':'v0 + v1 + v2'}],'actions':acts,'reward':'v3',
        'invariants':['v0 >= 0 && v1 >= 0 && v2 >= 0'],'terminations':['false'],'horizon':1000}

def perm_spec(sp):
    p=sp['params']; init=p['initial_full']; cap=p['cap']; n=3
    vars=[{'name':f'v{i}','kind':'state','type':'int','default':init[i]} for i in range(9)]
    vars.append({'name':'v9','kind':'derived','type':'int','default':init[9]})
    acts=[]
    for l in p['labels']:
        parts=l.split(':'); op=parts[0]; idx=int(parts[1]); val=int(parts[2])
        ei=f'v{idx}'; si=f'v{3+idx}'; ri=f'v{6+idx}'
        if op=='write':
            pre=[f'{ei} == 0 || {ri} == 0']
            size=f'if {ei} == 1 then (if {si} + {val} >= {cap} then {cap} else {si} + {val}) else (if {val} >= {cap} then {cap} else {val})'
            eff=[{'target':ei,'value':'1'},{'target':si,'value':size},{'target':ri,'value':'0'}]
            acts.append({'name':l,'pre':pre,'effects':eff})
        elif op=='chmod_ro': acts.append({'name':l,'pre':[f'{ei} == 1'],'effects':[{'target':ri,'value':'1'}]})
        elif op=='chmod_rw': acts.append({'name':l,'pre':[f'{ei} == 1'],'effects':[{'target':ri,'value':'0'}]})
        elif op=='delete': acts.append({'name':l,'pre':[f'{ei} == 1'],'effects':[{'target':ei,'value':'0'},{'target':si,'value':'0'},{'target':ri,'value':'0'}]})
    return {'name':sp['id'],'version':1,'variables':vars,'rules':[{'target':'v9','expr':'v3 + v4 + v5'}],'actions':acts,'reward':'v9',
            'invariants':['v9 >= 0'],'terminations':['false'],'horizon':1000}

def sqlite_unique_spec(sp):
    p=sp['params']; init=p['initial_full']; labels=p['labels']
    vars=[{'name':f'v{i}','kind':'state','type':'int','default':init[i]} for i in range(7)]
    acts=[]
    for l in labels:
        parts=l.split(':')
        if parts[0] in ('add','set'):
            idx=int(parts[1]); q=int(parts[2]); ei=f'v{2*idx}'; qi=f'v{2*idx+1}'
            others=[j for j in range(3) if j!=idx]
            unique=[f'!(v{2*j} == 1 && v{2*j+1} == {q})' for j in others]
            if parts[0]=='add':
                pre=[f'{ei} == 0']+unique
                eff=[{'target':ei,'value':'1'},{'target':qi,'value':str(q)},{'target':'v6','value':'1'}]
            else:
                pre=[f'{ei} == 1']+unique
                eff=[{'target':qi,'value':str(q)},{'target':'v6','value':'0'}]
            acts.append({'name':l,'pre':pre,'effects':eff})
        elif parts[0]=='remove':
            idx=int(parts[1]); ei=f'v{2*idx}'; qi=f'v{2*idx+1}'
            acts.append({'name':l,'pre':[f'{ei} == 1'],'effects':[{'target':ei,'value':'0'},{'target':qi,'value':'0'},{'target':'v6','value':'1'}]})
        else:
            acts.append({'name':l,'effects':[{'target':'v6','value':'0'}]})
    return {'name':sp['id'],'version':1,'variables':vars,'actions':acts,'reward':'v6','invariants':['v6 >= 0'],'terminations':['false'],'horizon':1000}

BUILDERS={'mod_advance':mod_spec,'coupled_counters':coupled_spec,'entity_permissions':perm_spec,'sqlite_unique':sqlite_unique_spec}
def main():
    drv=NativeDriver(Path(DRIVER)); recs=[]; t0=time.perf_counter()
    try:
        for kind,builder in BUILDERS.items():
            for i,sp in enumerate(specs(kind)[:2]):
                dom=builder(sp); sched,truth=valid_schedule(sp,1000,sp['seed']+333000)
                # compile first
                comp=drv.compile(dom)
                rec={'id':sp['id'],'kind':kind,'compile':comp.get('ok'),'compile_error':comp.get('error'),'requested':len(sched)}
                if comp.get('ok'):
                    for H in (80,1000):
                        rr=drv.run(dom,sched[:H],engine='incremental')
                        if not rr.get('ok'):
                            rec[f'H{H}']={'ok':False,'error':rr.get('error'),'at':rr.get('at'),'steps':len(rr.get('states',[]))-1}
                        else:
                            states=rr['states'][1:]; rewards=rr['rewards']; terms=rr['terminated']; invs=rr['invariants']
                            matched=0; first=None
                            for j in range(min(H,len(truth))):
                                trow=truth[j]; bad=[]
                                if list(states[j])!=trow['state']: bad.append('state')
                                if rewards[j]!=trow['reward']: bad.append('reward')
                                if terms[j]!=trow['terminated']: bad.append('terminated')
                                if [bool(x) for x in invs[j]]!=trow['invariants']: bad.append('invariants')
                                if bad:
                                    if first is None: first={'step':j+1,'action':trow['action'],'tags':bad,'pred':states[j],'true':trow['state']}
                                    break
                                matched+=1
                            rec[f'H{H}']={'ok':True,'matched':matched,'complete':matched==H,'first_error':first}
                recs.append(rec); print(sp['id'],kind,'compile',rec['compile'],'H80',rec.get('H80',{}).get('complete'),'H1000',rec.get('H1000',{}).get('complete'),flush=True)
    finally: drv.close()
    out={'builder':'diagnostic exact Graph IR (oracle-assisted; NOT automatic discovery)','records':recs,'wall_s':time.perf_counter()-t0}
    (RAW/'diagnostic_representability.json').write_text(json.dumps(out,indent=1,default=str)+'\n'); print(json.dumps(out,indent=1)[:3000])
if __name__=='__main__': main()

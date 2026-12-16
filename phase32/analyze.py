from __future__ import annotations
import json, sys
from pathlib import Path
from collections import Counter, defaultdict
ARMS=('A','B','C')
def load(p): return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def summarize(rows):
    out={'n':len(rows),'by_arm':{},'by_family':{}}
    def arm_stats(items,arm):
        aa=[r for r in items if arm in r and r[arm].get('status')!='ERROR']
        d={'n':len(aa)}
        if not aa: return d
        d['no_candidate']=sum(1 for r in aa if r[arm].get('selected_descriptor') is None or (r[arm].get('pool_size',0)==0))
        d['candidates_no_correct']=sum(1 for r in aa if r[arm].get('pool_size',0)>0 and not r[arm].get('audit',{}).get('available',False) and not r[arm].get('audit',{}).get('audit_unresolved',False))
        d['correct_available_wrong_selected']=sum(1 for r in aa if r[arm].get('audit',{}).get('available',False) and not r[arm].get('audit',{}).get('selected_correct',False))
        d['correct_selected']=sum(1 for r in aa if r[arm].get('audit',{}).get('selected_correct',False))
        d['audit_unresolved']=sum(1 for r in aa if r[arm].get('audit',{}).get('audit_unresolved',False))
        d['errors']=sum(1 for r in items if arm in r and r[arm].get('status')=='ERROR')
        for h in ('80','1000'):
            ans=sum(r[arm]['metrics'][h]['answered'] for r in aa); wr=sum(r[arm]['metrics'][h]['wrong'] for r in aa); ex=sum(r[arm]['metrics'][h]['exact'] for r in aa)
            d[h]={'answered':ans,'wrong':wr,'exact':ex,'coverage_pct':round(100*ans/(2*int(h)*len(aa)),4) if aa else None,'error_pct_answered':round(100*wr/ans,4) if ans else None}
        d['actions']={'mean':round(sum(r[arm]['actions'] for r in aa)/len(aa),2),'max':max(r[arm]['actions'] for r in aa)}
        d['actions_leq100']=all(r[arm]['actions']<=100 for r in aa)
        d['cpu_s']={'mean':round(sum(r[arm]['cpu_s'] for r in aa)/len(aa),4),'max':max(r[arm]['cpu_s'] for r in aa),'sum':round(sum(r[arm]['cpu_s'] for r in aa),2)}
        d['truncations']=sum(1 for r in aa if (r[arm].get('search_stats') or {}).get('truncated') or (r[arm].get('search_stats') or {}).get('prefix_stats',{}).get('truncated'))
        d['statuses']=dict(Counter(r[arm].get('status') for r in aa))
        d['pool_sizes']={'mean':round(sum(r[arm].get('pool_size',0) for r in aa)/len(aa),2),'max':max(r[arm].get('pool_size',0) for r in aa)}
        return d
    def paired(items,a,b,field='80'):
        gains80=losses80=gains1000=losses1000=0; cov_g=cov_l=err_g=err_l=0; reg=[]; imp=[]
        for r in items:
            if a not in r or b not in r or 'metrics' not in r.get(a,{}) or 'metrics' not in r.get(b,{}): continue
            ea=r[a]['metrics']['80']['exact']; eb=r[b]['metrics']['80']['exact']
            if eb and not ea: gains80+=1; imp.append(r['id'])
            if ea and not eb: losses80+=1; reg.append(r['id'])
            e1a=r[a]['metrics']['1000']['exact']; e1b=r[b]['metrics']['1000']['exact']
            if e1b and not e1a: gains1000+=1
            if e1a and not e1b: losses1000+=1
            if r[b]['metrics']['80']['answered']>r[a]['metrics']['80']['answered']: cov_g+=1
            if r[b]['metrics']['80']['answered']<r[a]['metrics']['80']['answered']: cov_l+=1
            if r[b]['metrics']['80']['wrong']<r[a]['metrics']['80']['wrong']: err_g+=1
            if r[b]['metrics']['80']['wrong']>r[a]['metrics']['80']['wrong']: err_l+=1
        return {'exact80_gains':gains80,'exact80_losses':losses80,'exact1000_gains':gains1000,'exact1000_losses':losses1000,
                'coverage80_world_gains':cov_g,'coverage80_world_losses':cov_l,'wrong80_world_fewer':err_g,'wrong80_world_more':err_l,
                'regressed_world_ids':reg[:100],'improved_world_ids':imp[:100]}
    for arm in ARMS: out['by_arm'][arm]=arm_stats(rows,arm)
    fams=sorted(set(r['family'] for r in rows))
    for f in fams:
        items=[r for r in rows if r['family']==f]; out['by_family'][f]={'n':len(items),'arms':{a:arm_stats(items,a) for a in ARMS},
            'B_vs_A':paired(items,'A','B'),'C_vs_A':paired(items,'A','C'),'C_vs_B':paired(items,'B','C')}
    out['B_vs_A']=paired(rows,'A','B'); out['C_vs_A']=paired(rows,'A','C'); out['C_vs_B']=paired(rows,'B','C')
    return out
def main():
    raw=Path(sys.argv[1]); outpath=Path(sys.argv[2]) if len(sys.argv)>2 else raw/'analysis.json'
    out={'schema':'phase32_analysis_v1','sets':{}}
    for p in sorted(raw.glob('*.jsonl')):
        if p.name in ('historical.jsonl','phase30_new.jsonl','fresh.jsonl'): continue
        rows=load(p); out['sets'][p.stem]=summarize(rows)
    outpath.write_text(json.dumps(out,indent=1,default=str))
    for name,S in out['sets'].items():
        print('==',name,'n',S['n'])
        for a in ARMS:
            d=S['by_arm'][a]; print(a,'nocand',d.get('no_candidate'),'allwrong',d.get('candidates_no_correct'),'wrongsel',d.get('correct_available_wrong_selected'),'corsel',d.get('correct_selected'),'unres',d.get('audit_unresolved'),'ex80',d.get('80',{}).get('exact'),'ex1000',d.get('1000',{}).get('exact'),'cov80',d.get('80',{}).get('coverage_pct'),'err80',d.get('80',{}).get('error_pct_answered'),'cpu',d.get('cpu_s'),'trunc',d.get('truncations'),'errs',d.get('errors'))
        print(' BvsA',S['B_vs_A']); print(' CvsA',S['C_vs_A']); print(' CvsB',S['C_vs_B'])
if __name__=='__main__': main()

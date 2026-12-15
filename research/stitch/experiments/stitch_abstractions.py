import json, pickle, subprocess, time, resource, hashlib, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
RAW=ROOT/'research/stitch/raw'; RAW.mkdir(parents=True,exist_ok=True)
STITCH=ROOT/'research/stitch/upstream/target/release/compress'

def to_sexpr(e):
    if not isinstance(e,tuple): return str(e)
    tag=e[0]
    if tag=='const':
        v=e[1]
        if isinstance(v,bool): return 'true' if v else 'false'
        return f"c{str(v).replace('-','m').replace('.','d')}"
    if tag in ('var','param'): return e[1]
    if tag=='not': return f"(not {to_sexpr(e[1])})"
    if tag=='neg': return f"(neg {to_sexpr(e[1])})"
    if tag=='if': return f"(if {to_sexpr(e[1])} {to_sexpr(e[2])} {to_sexpr(e[3])})"
    op={'add':'+','sub':'-','mul':'*','div':'div','mod':'mod','and':'and','or':'or','imp':'imp','eq':'eq','ne':'ne','lt':'lt','le':'le','gt':'gt','ge':'ge'}.get(tag,tag)
    return f"({op} {to_sexpr(e[1])} {to_sexpr(e[2])})"

def main():
    mem=json.loads((RAW/'memory_param.json').read_text())
    programs=[]; seen=set(); meta=[]
    for k,rec in mem.items():
        mp=rec.get('model_path')
        if not mp or not Path(mp).exists(): continue
        with open(mp,'rb') as f: model=pickle.load(f)
        for label,rule in model.actions.items():
            pre=to_sexpr(rule.precondition)
            effs=[f"(set {t} {to_sexpr(x)})" for t,x in sorted(rule.effects.items())]
            prog=f"(action {pre} {' '.join(effs) if effs else '(noop)'})"
            if prog not in seen:
                seen.add(prog); programs.append(prog); meta.append({'key':k,'action':label})
    # add repeated variants to exercise compression across creates
    corpus=programs
    inp=RAW/'stitch_rule_corpus.json'; inp.write_text(json.dumps(corpus,indent=1))
    cmd=[str(STITCH),str(inp),'--max-arity=3','--iterations=5','--show-rewritten']
    t0=time.perf_counter()
    p=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    wall=time.perf_counter()-t0
    log=p.stdout+p.stderr
    (RAW/'stitch_rule_compress.log').write_text(log)
    # extract summary
    inventions=[]; cost_before=cost_after=None; time_ms=None
    for line in log.splitlines():
        if 'Found' in line and 'inventions' in line:
            try: inventions=int(line.split()[1])
            except: pass
        if 'Cost Improvement' in line:
            import re
            m=re.search(r'\(([^)]+) better\)\s+(\d+)\s+->\s+(\d+)',line)
            if m: cost_before=int(m.group(2)); cost_after=int(m.group(3)); ratio=m.group(1)
        if line.startswith('Time:') and line.endswith('ms'):
            try: time_ms=int(line.split()[1].replace('ms',''))
            except: pass
    out={'corpus_programs':len(corpus),'inventions':inventions,'cost_before':cost_before,'cost_after':cost_after,
         'compression_ratio': (cost_before/cost_after if cost_before and cost_after else None),'stitch_time_ms':time_ms,
         'wall_s':wall,'returncode':p.returncode,'output_tail':log[-3000:],'programs_sample':corpus[:5]}
    (RAW/'stitch_abstractions.json').write_text(json.dumps(out,indent=1)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='output_tail'},indent=1))
if __name__=='__main__': main()

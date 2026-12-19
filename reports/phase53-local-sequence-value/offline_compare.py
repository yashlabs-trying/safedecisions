import json,re,sqlite3,sys
from pathlib import Path
sys.path.insert(0,'/Users/harshvardhansinghshekhawat/phase53-local-sequence-value')
from phase37.grid import GridObservation,GridAction
from phase39.learn import Episode
from phase53.local53 import local_rules_value,sequence_plan
from phase45.planner import mismatch,legal_actions
con=sqlite3.connect('/Users/harshvardhansinghshekhawat/phase51-local-effect-learning/reports/phase51-local-effect-learning/raw/planning_local/run.sqlite3'); rows={r['task_id']:r for r in (json.loads(p) for (p,) in con.execute('select payload from tasks'))}; con.close()
out={}
for tid in ['Y59YE','J8BRV','MCS9F','QCP42','X388P','X53FB','XMNH7','YXXD3']:
 r=rows[tid]; text=(Path(r['task_dir'])/'task_stdout.log').read_text(); i=text.find('Here is the initial state of the grid:'); j=text.find('[[',i); g0,_=json.JSONDecoder().raw_decode(text[j:]); init=GridObservation.from_runner_rows(g0)
 chunks=re.split(r'^\[20\d\d-[^\n]*Agent action: ([^\n]+)\n',text,flags=re.M); ia=[]; io=[]; goto=False
 for k in range(1,len(chunks),2):
  act=chunks[k].strip(); body=chunks[k+1]
  if act=='go-to-test': goto=True; continue
  if not goto and act!='quit':
   pos=body.find('[[',body.find('Observation:'))
   if pos>=0:
    try: g,_=json.JSONDecoder().raw_decode(body[pos:])
    except Exception: g=None
    if isinstance(g,list) and g and isinstance(g[0],list):
     a=GridAction.click(int(act.split()[2]),int(act.split()[1])) if act.startswith('click ') else GridAction.from_runner(act,init)
     if a.kind!='unknown': ia.append(a); io.append(GridObservation.from_runner_rows(g))
 pj=[]
 for m in re.finditer(r'\{"render":',text):
  try: d,_=json.JSONDecoder().raw_decode(text[m.start():]); pj.append(d)
  except Exception: pass
 rules,sc=local_rules_value([Episode(init,ia,[init]+io)]); g=GridObservation.from_runner_rows(pj[0]['render']); goal=GridObservation.from_runner_rows(pj[0]['goal']); mask=pj[0]['highlight_mask']; names=['left','right','up','down','click [0-15] [0-15]','noop','quit']; seq=sequence_plan(g,(),goal,mask,names,rules,3); live=[a['action'] for a in r.get('planning_record',{}).get('actions',[])[:3]]
 out[tid]={'value_rules':len(rules),'seq_first':seq['first'].text if seq else None,'seq_pred_mis':seq['pred_mismatch'] if seq else None,'seq_seq':seq['seq'] if seq else None,'live_first3':live,'changed_first':bool(seq and live and seq['first'].text!=live[0])}
# X53FB sequence at each actual planning state
r=rows['X53FB']; text=(Path(r['task_dir'])/'task_stdout.log').read_text(); pj=[]
for m in re.finditer(r'\{"render":',text):
 try: d,_=json.JSONDecoder().raw_decode(text[m.start():]); pj.append(d)
 except Exception: pass
# reconstruct init/explore
i=text.find('Here is the initial state of the grid:'); j=text.find('[[',i); g0,_=json.JSONDecoder().raw_decode(text[j:]); init=GridObservation.from_runner_rows(g0); chunks=re.split(r'^\[20\d\d-[^\n]*Agent action: ([^\n]+)\n',text,flags=re.M); ia=[]; io=[]; goto=False
for k in range(1,len(chunks),2):
 act=chunks[k].strip(); body=chunks[k+1]
 if act=='go-to-test': goto=True; continue
 if not goto and act!='quit':
  pos=body.find('[[',body.find('Observation:'))
  if pos>=0:
   try: g,_=json.JSONDecoder().raw_decode(body[pos:])
   except Exception: g=None
   if isinstance(g,list) and g and isinstance(g[0],list):
    a=GridAction.click(int(act.split()[2]),int(act.split()[1])) if act.startswith('click ') else GridAction.from_runner(act,init)
    if a.kind!='unknown': ia.append(a); io.append(GridObservation.from_runner_rows(g))
rules,sc=local_rules_value([Episode(init,ia,[init]+io)]); goal=GridObservation.from_runner_rows(pj[0]['goal']); mask=pj[0]['highlight_mask']; acts=[a['action'] for a in r['planning_record']['actions']]; seqs=[]
for k in range(min(8,len(acts))):
 g=GridObservation.from_runner_rows(pj[k]['render']); s=sequence_plan(g,(),goal,mask,['left','right','up','down','click [0-15] [0-15]','noop','quit'],rules,3); seqs.append({'tick':k+1,'actual':acts[k],'seq_first':s['first'].text if s else None,'seq_pred':s['pred_mismatch'] if s else None,'seq':s['seq'] if s else None,'changed':bool(s and s['first'].text!=acts[k])})
out['X53FB_trace']=seqs
Path('reports/phase53-local-sequence-value/offline_compare.json').write_text(json.dumps(out,indent=1)); print(json.dumps(out,indent=1))

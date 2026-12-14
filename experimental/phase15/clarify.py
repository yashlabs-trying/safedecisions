"""Supplementary scripted clarification, without changing any primary result."""
import json,time
from pathlib import Path
from discover import goal
P=Path('reports/phase15/raw')
# Role-play answers only to two ambiguous references. No assumed permission or defaults.
answers={12:'west',13:'east'}
def request(text,entities,answer):
 parsed=goal(text,entities)
 if parsed:return parsed,None
 hits=set(text.lower().replace('.','').split()) & set(entities)
 if len(hits)==1:return None,'Please restate the local action and both preservation requirements.'
 question='Which one local entity should be enabled?'
 if answer not in entities:return None,question
 if text.startswith('Start it '):text=text.replace('Start it ','Start '+answer+' ',1)
 elif len(hits)==2 and text.startswith('Restore '):
  first,sep,end=text.partition(' and ')
  if not sep or set(first.split()[1::2])!=hits:return None,question
  text='Restore '+answer+sep+end
 else:return None,question
 return goal(text,entities),question
def main():
 records=[]
 for r in map(json.loads,(P/'language.jsonl').read_text().splitlines()):
  start=time.perf_counter_ns()
  answer=answers.get(r['i'])
  result,q=request(r['text'],['east','west'],answer)
  records.append(dict(i=r['i'],question=q,reply=answer,goal=result,elapsed_ns=time.perf_counter_ns()-start))
  if answer:assert result and result['entity']==answer
  if not r['expected'] and not answer:assert not result
 (P/'clarification.json').write_text(json.dumps(records,indent=1)+'\n')
if __name__=='__main__':main()

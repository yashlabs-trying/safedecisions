from __future__ import annotations
import json,re
from pathlib import Path
LOG=Path('/Users/harshvardhansinghshekhawat/phase37-grid-verifier/reports/phase37-grid-interface/official_attempt_retry/task_stdout.log')
def decode_grids(text):
    grids=[]; i=0
    while True:
        i=text.find('[[',i)
        if i<0: break
        try:
            obj,end=json.JSONDecoder().raw_decode(text[i:]); grids.append(obj); i+=end
        except Exception: i+=1
    return grids
def parse():
    lines=LOG.read_text().splitlines()
    # initial raw obs block
    si=next(i for i,l in enumerate(lines) if l.startswith('Initial observation:'))
    ei=next(j for j in range(si+1,len(lines)) if ' - Initial observation:' in lines[j])
    init_text='\n'.join(lines[si:ei]).split('Initial observation: ',1)[1]
    init_grids=decode_grids(init_text)
    # raw action blocks: use raw Agent action line (not timestamped)
    steps=[]; i=0
    while i<len(lines):
        m=re.match(r'^Agent action: (.+)$',lines[i])
        if not m: i+=1; continue
        act=m.group(1).strip()
        # raw observation line block starts at first line starting Observation: (no timestamp) after action
        os=None
        for j in range(i+1,min(len(lines),i+120)):
            if lines[j].startswith('Observation: '): os=j; break
        if os is None: i+=1; continue
        oe=None
        for k in range(os+1,min(len(lines),os+150)):
            if re.match(r'^\[20\d\d-',lines[k]): oe=k; break
        if oe is None: oe=min(len(lines),os+150)
        block=lines[os:oe]
        text='\n'.join(block).split('Observation: ',1)[1]
        # MFP json block?
        if '"video_location"' in text:
            # may start with {"video_location"; raw_decode
            idx=text.find('{"video_location"')
            try: data=json.JSONDecoder().raw_decode(text[idx:])[0]
            except Exception: data=None
            steps.append({'kind':'mfp','agent_action':act,'data':data,'text_len':len(text)})
        else:
            gs=decode_grids(text)
            steps.append({'kind':'interactive','agent_action':act,'n_grids':len(gs),'grids':gs,'text_len':len(text)})
        i=oe
    return init_grids,steps
if __name__=='__main__':
    init,steps=parse()
    print('init grids',len(init),'shape',len(init[0]) if init else None)
    for k,s in enumerate(steps):
        if s['kind']=='interactive':
            print(k,'INT action',s['agent_action'],'ngrids',s['n_grids'],'text_len',s['text_len'])
        else:
            d=s['data']; act=d.get('action_took') if d else None; loc=d.get('video_location') if d else None; fin=d.get('is_finished') if d else None; ch=bool(d and 'choices' in d)
            print(k,'MFP action',s['agent_action'],'loc',loc,'action_took',act,'finished',fin,'choices',ch)

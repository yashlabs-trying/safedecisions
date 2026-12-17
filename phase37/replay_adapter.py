"""Replay recorded public pilot observations through the same MARAProtocol adapter entry point."""
from __future__ import annotations
import json, re, sys, traceback
from pathlib import Path
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
from phase37.autumn_adapter import Phase37GridAdapterServicer, Phase37Unknown
LOG=Path('/Users/harshvardhansinghshekhawat/autumnbench-pilot/phase37_pilot/task_stdout.log')
def parse_recorded_log():
    lines=LOG.read_text().splitlines()
    # initial observation raw block: starts with 'Initial observation:' and ends before timestamped log line for it
    start=None
    for i,l in enumerate(lines):
        if l.startswith('Initial observation:'):
            start=i; break
    end=None
    for j in range(start+1,len(lines)):
        if ' - Initial observation:' in lines[j]: end=j; break
    initial='\n'.join(lines[start:end]).split('Initial observation: ',1)[1]
    actions=[]; obs_blocks=[]; cur_i=end
    # find raw action lines and following raw observation block until timestamped copy or next Step
    for i in range(end,len(lines)):
        m=re.match(r'^Agent action: (.+)$',lines[i])
        if not m: continue
        act=m.group(1).strip()
        # raw observation begins at later line starting 'Observation: ' exactly (no timestamp)
        obs_start=None
        for j in range(i+1,min(i+120,len(lines))):
            if lines[j].startswith('Observation: '):
                obs_start=j; break
        if obs_start is None: break
        obs_end=len(lines)
        for k in range(obs_start+1,len(lines)):
            if re.match(r'^\[20\d\d-',lines[k]):
                obs_end=k; break
        block='\n'.join(lines[obs_start:obs_end])
        obs=block.split('Observation: ',1)[1]
        actions.append(act); obs_blocks.append(obs)
        # stop after four moves (click failed before execution)
        if len(actions)>=4: break
    return initial,actions,obs_blocks
def replay(adapter_cls=Phase37GridAdapterServicer):
    initial,actions,obs_blocks=parse_recorded_log()
    assert len(actions)==4 and actions==['left','right','up','down'],(actions,len(obs_blocks))
    ad=adapter_cls()
    cfg={'env_name':'7WWW9','task_name':'mfp','max_interaction_steps':'100','render_mode':'text','seed':'0','data_dir':'x','logging_path':'x'}
    ad.Initialize(agent_pb2.AgentInitializeRequest(config=cfg),None)
    ad.Reset(agent_pb2.AgentResetRequest(initial_observation=env_pb2.Observation(text_data=initial)),None)
    action_names=['left','right','up','down','click [0-15] [0-15]','noop','quit','go-to-test','reset']
    space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=a) for a in action_names],is_continuous=False)
    cur=initial; trace=[]; err=None; emitted_click=None
    try:
        for i,(recorded,next_obs) in enumerate(zip(actions,obs_blocks)):
            resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=cur),reactive_action_space=space),None)
            emitted=resp.action.text_data; trace.append({'step':i+1,'recorded':recorded,'emitted':emitted})
            assert emitted==recorded,(emitted,recorded)
            ad.Feedback(agent_pb2.FeedbackRequest(previous_observation=env_pb2.Observation(text_data=cur),action=env_pb2.Action(text_data=recorded),current_observation=env_pb2.Observation(text_data=next_obs),reward=0.0,is_terminal=False,info={}),None)
            cur=next_obs
        # next planned action should be the first click; this path raised on the frozen buggy revision
        resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=cur),reactive_action_space=space),None)
        emitted_click=resp.action.text_data
        # consume a synthetic post-click observation at runner row=3,col=7 (runner click text is click col row)
        assert emitted_click=='click 7 3',emitted_click
        from phase37.autumn_adapter import parse_interactive_grid
        before=parse_interactive_grid(cur); rows=before.to_runner_rows(); rows[3][7]='red'
        after_text=json.dumps(rows)
        ev_before=len(ad.learner.evidence)
        ad.Feedback(agent_pb2.FeedbackRequest(previous_observation=env_pb2.Observation(text_data=cur),action=env_pb2.Action(text_data=emitted_click),current_observation=env_pb2.Observation(text_data=after_text),reward=0.0,is_terminal=False,info={}),None)
        consumed={'evidence_before':ev_before,'evidence_after':len(ad.learner.evidence),'current_cell_3_7':ad.current_grid.cell(3,7),'pending_action_after':ad.pending_action is not None}
        assert consumed['evidence_after']==ev_before+1 and consumed['current_cell_3_7']=='red' and not consumed['pending_action_after']
    except Exception as exc:
        err={'type':type(exc).__name__,'message':str(exc),'trace':traceback.format_exc()[-800:]}
    return {'trace':trace,'emitted_click':emitted_click,'error':err,'consumed':locals().get('consumed'),'recorded_log_actions':actions}
if __name__=='__main__':
    out=replay(); Path('reports/phase37-grid-interface/raw/adapter_replay.json').write_text(json.dumps(out,indent=1,default=str)); print(json.dumps({k:v for k,v in out.items() if k!='error'},indent=2)); print('error',out['error']['type'] if out['error'] else None,out['error']['message'] if out['error'] else '')

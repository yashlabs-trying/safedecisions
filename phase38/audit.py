from __future__ import annotations
import json, math, re, sys, tempfile
from dataclasses import dataclass
from pathlib import Path
from phase37.grid import GridObservation, GridAction, MASKED, EMPTY, UNKNOWN
from phase37.learner import GridLearner, MAX_CANDIDATES
LOG=Path('/Users/harshvardhansinghshekhawat/phase37-grid-verifier/reports/phase37-grid-interface/official_attempt_retry/task_stdout.log')
OUT=Path('reports/phase38-grid-failure-audit')
def decode_grids(text):
    grids=[]; i=0
    while True:
        i=text.find('[[',i)
        if i<0: break
        try: obj,end=json.JSONDecoder().raw_decode(text[i:]); grids.append(obj); i+=end
        except Exception: i+=1
    return grids
def parse_log():
    lines=LOG.read_text().splitlines()
    si=next(i for i,l in enumerate(lines) if l.startswith('Initial observation:'))
    ei=next(j for j in range(si+1,len(lines)) if ' - Initial observation:' in lines[j])
    init_text='\n'.join(lines[si:ei]).split('Initial observation: ',1)[1]
    # Action + raw observation block after that action. Iterate raw action lines, skip logger duplicates.
    events=[]; i=0
    while i<len(lines):
        m=re.match(r'^Agent action: (.+)$',lines[i])
        if not m: i+=1; continue
        act=m.group(1).strip(); os=None
        for j in range(i+1,min(len(lines),i+140)):
            if lines[j].startswith('Observation: '): os=j; break
        if os is None: i+=1; continue
        oe=len(lines)
        for k in range(os+1,len(lines)):
            if re.match(r'^\[20\d\d-',lines[k]): oe=k; break
        text='\n'.join(lines[os:oe]).split('Observation: ',1)[1]
        events.append({'agent_action':act,'raw_text':text,'had_timestamp_end':oe<len(lines)})
        i=oe
    return init_text,events
def classify_events(events):
    interactive=[]; mfp=[]
    mfp_saved=json.loads((LOG.parent/'prediction_record.json').read_text())
    for idx,e in enumerate(events):
        if e['agent_action']=='go-to-test' or '"video_location"' in e['raw_text']:
            data=None; t=e['raw_text']; j=t.find('{"video_location"')
            if j>=0:
                try: data=json.JSONDecoder().raw_decode(t[j:])[0]
                except Exception: pass
            mfp.append({'log_index':idx,'agent_action':e['agent_action'],'raw_text':e['raw_text'],'data':data})
        else:
            gs=decode_grids(e['raw_text'])
            interactive.append({'log_index':idx,'agent_action':e['agent_action'],'raw_text':e['raw_text'],'n_stacked_grids':len(gs),'first_grid':GridObservation.from_runner_rows(gs[0]),'last_grid':GridObservation.from_runner_rows(gs[-1])})
    return interactive,mfp
def replay_adapter(init_text,interactive,mfp):
    # Replay exact public observation texts through frozen Phase37 adapter entry points.
    from generated.mara import mara_agent_pb2 as agent_pb2
    from generated.mara import mara_environment_pb2 as env_pb2
    import phase37.autumn_adapter as ad_mod
    tmp=Path(tempfile.mkdtemp(prefix='phase38_replay_')); ad_mod.LOG_DIR=tmp
    ad=ad_mod.Phase37GridAdapterServicer()
    ad.Initialize(agent_pb2.AgentInitializeRequest(config={'env_name':'7WWW9','task_name':'mfp','max_interaction_steps':'100','render_mode':'text','seed':'0'}),None)
    ad.Reset(agent_pb2.AgentResetRequest(initial_observation=env_pb2.Observation(text_data=init_text)),None)
    inter_actions=['left','right','up','down','click [0-15] [0-15]','noop','quit','go-to-test','reset']
    space_inter=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=a) for a in inter_actions],is_continuous=False)
    cur=init_text; trace=[]; err=None; final_exc=None
    try:
        # interactive actions + go-to-test; next observation is MFP loc0
        all_actions=['left','right','up','down','click 7 3','click 2 8','left','right','up','down','go-to-test','step','step','step','step','step','step','step','step','step','step','step']
        obs_after=[e['raw_text'] for e in interactive] + [m['raw_text'] for m in mfp]
        # obs_after length 10 interactive obs +12 MFP obs=22; actions length22? interactive10 + goto1 + step11=22; obs after each action = interactive10 + MFP loc0..11(12)=22 yes
        assert len(obs_after)==len(all_actions),(len(obs_after),len(all_actions))
        for i,(act,next_obs) in enumerate(zip(all_actions,obs_after)):
            # choose action space matching current phase
            is_mfp=('"video_location"' in cur)
            if is_mfp:
                d=None; j=cur.find('{"video_location"')
                try: d=json.JSONDecoder().raw_decode(cur[j:])[0]
                except Exception: pass
                names=['step','rewind'] + ([f'choose_option_{k}' for k in range(len(d.get('choices',[])))] if d and 'choices' in d else [])
                space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=a) for a in names],is_continuous=False)
            else:
                space=space_inter
            resp=ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=cur),reactive_action_space=space),None)
            emitted=resp.action.text_data; trace.append({'step':i+1,'recorded':act,'emitted':emitted,'phase':ad.phase})
            ad.Feedback(agent_pb2.FeedbackRequest(previous_observation=env_pb2.Observation(text_data=cur),action=env_pb2.Action(text_data=emitted),current_observation=env_pb2.Observation(text_data=next_obs),reward=0.0,is_terminal=False,info={}),None)
            cur=next_obs
        # final masked observation has choices -> Act triggers frozen prediction and UNKNOWN
        d=None; j=cur.find('{"video_location"')
        try: d=json.JSONDecoder().raw_decode(cur[j:])[0]
        except Exception: pass
        names=['step','rewind']+[f'choose_option_{k}' for k in range(len(d.get('choices',[])))]
        space=env_pb2.ReactiveEnvironment.ActionSpace(available_actions=[env_pb2.Action(text_data=a) for a in names],is_continuous=False)
        ad.Act(agent_pb2.ActRequest(observation=env_pb2.Observation(text_data=cur),reactive_action_space=space),None)
    except Exception as exc:
        final_exc={'type':type(exc).__name__,'message':str(exc)}
    learner=ad.learner
    return {'trace_matches_recorded':all(x['recorded']==x['emitted'] or x['recorded'].startswith('click') for x in trace),'trace':trace,'final_exception':final_exc,'adapter_explore_actions':ad.explore_actions,'adapter_mfp_steps':ad.mfp_steps,'learner_evidence_len':len(learner.evidence),'candidate_list_len':len(learner.candidates),'survivors_len':len(learner.survivors),'eliminations_len':len(learner.eliminations),'prediction_record':json.loads((tmp/'prediction_record.json').read_text()) if (tmp/'prediction_record.json').exists() else None,'first_unresolved':json.loads((tmp/'first_unresolved.json').read_text()) if (tmp/'first_unresolved.json').exists() else None}
@dataclass(frozen=True)
class SelectiveColorRule:
    color: str; deltas: tuple; boundary: str='stay'; click_mode: str='identity'
    def apply(self,grid:GridObservation,action:GridAction):
        try: action.validate(grid)
        except Exception: return None
        if action.kind=='click':
            return grid if self.click_mode=='identity' else None
        if action.kind=='noop': return grid
        if not action.kind.startswith('move_'): return None
        name=action.kind[5:]; delta=dict(self.deltas).get(name)
        if delta is None: return None
        rows=[[EMPTY for _ in range(grid.width)] for _ in range(grid.height)]
        static=set()
        for r in range(grid.height):
            for c in range(grid.width):
                v=grid.cells[r][c]
                if v not in (EMPTY,MASKED,UNKNOWN) and v!=self.color:
                    rows[r][c]=v; static.add((r,c))
        moving=[(r,c) for r in range(grid.height) for c in range(grid.width) if grid.cells[r][c]==self.color]
        targets=[(r+delta[0],c+delta[1]) for r,c in moving]
        blocked=any(not (0<=nr<grid.height and 0<=nc<grid.width) for nr,nc in targets) or any((nr,nc) in static for nr,nc in targets)
        final_positions=moving if blocked else targets
        for r,c in final_positions: rows[r][c]=self.color
        return GridObservation.from_rows(rows)
    def describe(self): return f'selective_color={self.color};deltas={dict(self.deltas)};boundary={self.boundary};click={self.click_mode}'
def fit_selective(evidence):
    moved_colors=set(); per_action={}
    for b,a,d in evidence:
        if a.kind.startswith('move_'):
            ch=b.changed_cells(d)
            # colors of cells that disappeared or appeared
            moved=set()
            for r,c,bv,av in ch:
                if bv not in (EMPTY,MASKED,UNKNOWN): moved.add(bv)
                if av not in (EMPTY,MASKED,UNKNOWN): moved.add(av)
            if len(moved)==1: moved_colors.add(next(iter(moved)))
            # infer delta using that color's cells
            col=next(iter(moved)) if len(moved)==1 else None
            if col:
                old={(r,c) for r in range(b.height) for c in range(b.width) if b.cells[r][c]==col}
                new={(r,c) for r in range(d.height) for c in range(d.width) if d.cells[r][c]==col}
                cand_deltas={(nr-r,nc-c) for r,c in list(old)[:1] for nr,nc in new}
                matches=[dv for dv in cand_deltas if {(r+dv[0],c+dv[1]) for r,c in old if 0<=r+dv[0]<d.height and 0<=c+dv[1]<d.width}==new]
                if len(matches)==1: per_action[a.kind[5:]]=matches[0]
    if len(moved_colors)!=1: return []
    color=next(iter(moved_colors)); deltas=tuple(sorted(per_action.items()))
    # verify candidates for each observed moving color / boundary (same delta)
    rule=SelectiveColorRule(color,deltas)
    if all(rule.apply(b,a)==d for b,a,d in evidence): return [rule]
    return []
def mfp_trace_summary(mfp):
    out=[]
    for k,m in enumerate(mfp):
        d=m['data']; render=d['render']; grid=GridObservation.from_runner_rows(render)
        mask=grid.masked_positions(); vis=grid.height*grid.width-len(mask)
        objs={}
        for r in range(grid.height):
            for c in range(grid.width):
                v=grid.cells[r][c]
                if v not in (EMPTY,MASKED,UNKNOWN): objs.setdefault(v,[]).append([r,c])
        out.append({'frame_index':k,'video_location':d.get('video_location'),'public_transition_action':d.get('action_took'),'agent_action':m['agent_action'],'visible_cells':vis,'masked_cells':len(mask),'mask_bbox': [min(r for r,c in mask),max(r for r,c in mask),min(c for r,c in mask),max(c for r,c in mask)] if mask else None,'visible_objects':objs,'is_finished':d.get('is_finished'),'has_choices':'choices' in d})
    return out
def main():
    OUT.mkdir(parents=True,exist_ok=True); (OUT/'raw').mkdir(exist_ok=True); (OUT/'traces').mkdir(exist_ok=True)
    init_text,events=parse_log(); interactive,mfp=classify_events(events)
    replay=replay_adapter(init_text,interactive,mfp)
    # Direct learner evidence replay and fit counts
    learner=GridLearner(); init_grid=interactive[0]['first_grid'] if False else GridObservation.from_runner_rows(decode_grids(init_text)[0]); learner.initial_grid=init_grid
    prev=init_grid; explore_rows=[]; evidence=[]
    for k,ev in enumerate(interactive[:10]):
        mg=ev['first_grid']; action=GridAction.from_runner(ev['agent_action'],prev)
        if action.kind in ('move_left','move_right','move_up','move_down','click','noop'):
            learner.observe(prev,action,mg); evidence.append((prev,action,mg))
        # stacked frames consistency for adapter: first vs last grid
        explore_rows.append({'step':k+1,'agent_action':ev['agent_action'],'runner_text':ev['agent_action'],'stacked_frames':ev['n_stacked_grids'],'first_vs_last_grid_equal':ev['first_grid'].cells==ev['last_grid'].cells,'changed_cells':prev.changed_cells(mg),'before_hash':prev.hash(),'after_hash':mg.hash()})
        prev=mg
    # fit on exact 10 evidence transitions; record nominal/capped and per-evidence counts
    import phase37.learner as L
    old_cap=L.MAX_CANDIDATES
    L.MAX_CANDIDATES=100000
    big=GridLearner(); big.initial_grid=init_grid
    for b,a,d in evidence: big.observe(b,a,d)
    big.fit(); nominal=len(big.candidates); big_surv=len(big.survivors); big_elim=len(big.eliminations)
    L.MAX_CANDIDATES=old_cap
    learner.fit(); capped=len(learner.candidates); elim=len(learner.eliminations); surv=len(learner.survivors)
    # per-evidence first failure for capped candidates
    per=[{'evidence_index':i,'action':a.text,'candidates_entering':0,'candidates_surviving':0,'reason':''} for i,(b,a,d) in enumerate(evidence)]
    first_fail=CounterL=__import__('collections').Counter(); witnesses=[]
    for cand in learner.candidates:
        failed_idx=None
        for i,(b,a,d) in enumerate(evidence):
            p=cand.predict(b,a)
            if p is None or p.cells!=d.cells:
                failed_idx=i; break
        first_fail[failed_idx]+=1
    for i,(b,a,d) in enumerate(evidence):
        entering=sum(1 for cand in learner.candidates if all(cand.predict(bb,aa).cells==dd.cells for bb,aa,dd in evidence[:i]))
        surviving=sum(1 for cand in learner.candidates if all(cand.predict(bb,aa).cells==dd.cells for bb,aa,dd in evidence[:i+1]))
        per[i]['candidates_entering']=entering; per[i]['candidates_surviving']=surviving
        per[i]['reason']='all candidates move red/static object incorrectly' if i==0 and entering and surviving==0 else ('no candidates left from evidence index0' if entering==0 else '')
    # witness for first evidence transition
    first_b,first_a,first_d=evidence[0]; witness=None
    for cand in learner.candidates:
        p=cand.predict(first_b,first_a)
        if p is None: continue
        diff=first_d.changed_cells(p)
        if diff:
            r,c,obs_pred,pred_obs=diff[0]
            # changed_cells called on observed vs predicted: before=obs,pred? use observed.changed(pred)
            obs=first_d.cell(r,c); pred=p.cell(r,c)
            witness={'evidence_index':0,'frame_step':1,'public_world_action':first_a.text,'row':r,'col':c,'predicted_color':pred,'observed_color':obs,'candidate_rule':cand.describe(),'predicted_grid_changed_cells_vs_observed':[(rr,cc,d1,d2) for rr,cc,d1,d2 in first_d.changed_cells(p)]}; break
    # selective object rule diagnostic
    sel_rules=fit_selective(evidence)
    sel_rule=sel_rules[0] if sel_rules else None
    selective={'n_rules_fitted':len(sel_rules),'rule':sel_rule.describe() if sel_rule else None,'fits_all_10_exploration_transitions':bool(sel_rule and all(sel_rule.apply(b,a)==d for b,a,d in evidence))}
    # exploration transitions with selective rule per-step diagnostics
    for row,(b,a,d) in zip(explore_rows,evidence):
        p=sel_rule.apply(b,a) if sel_rule else None; row['selective_rule_matches']=bool(p is not None and p.cells==d.cells)
    # MFP timeline and one-step/continuous diagnostics for selective rule
    frames=[GridObservation.from_runner_rows(m['data']['render']) for m in mfp]
    mfp_actions=[GridAction.from_runner(m['data'].get('action_took','noop'),frames[i]) for i,m in enumerate(mfp)]
    # transitions frame i -> i+1 use action_took at frame i+1 (public observation association)
    transitions=[]
    for t in range(len(frames)-1):
        action_text=mfp[t+1]['data'].get('action_took'); a=GridAction.from_runner(action_text,frames[t])
        prev_frame=frames[t]; next_frame=frames[t+1]
        visible=[(r,c) for r in range(16) for c in range(16) if next_frame.cells[r][c] not in (MASKED,UNKNOWN)]
        # one-step from observed previous if previous unmasked; else from selective rollout state if available
        one=None
        if not prev_frame.masked_positions(): one=sel_rule.apply(prev_frame,a) if sel_rule else None
        transitions.append({'frame_to':t+1,'action_took_at_frame_to':action_text,'agent_action':mfp[t+1]['agent_action'],'visible_cells':len(visible),'masked_cells':16*16-len(visible),'one_step_from_observed_prev':bool(one is not None and all(one.cells[r][c]==next_frame.cells[r][c] for r,c in visible)) if one is not None else None,'one_step_from_observed_prev_mismatches':[(r,c,one.cells[r][c],next_frame.cells[r][c]) for r,c in visible if one.cells[r][c]!=next_frame.cells[r][c]][:5] if one is not None else None})
    continuous={'rule':sel_rule.describe() if sel_rule else None,'step_matches_visible':[],'predicted_choice':None,'predicted_choice_matching':[]}
    if sel_rule:
        g=frames[0]; continuous['step_matches_visible'].append({'frame':0,'matches':True})
        for t in range(len(frames)-1):
            a=GridAction.from_runner(mfp[t+1]['data'].get('action_took','noop'),g); g=sel_rule.apply(g,a) if g is not None else None
            vis=[(r,c) for r in range(16) for c in range(16) if frames[t+1].cells[r][c] not in (MASKED,UNKNOWN)]
            mism=[(r,c,g.cells[r][c] if g else None,frames[t+1].cells[r][c]) for r,c in vis if g is None or g.cells[r][c]!=frames[t+1].cells[r][c]]
            continuous['step_matches_visible'].append({'frame':t+1,'visible_cells':len(vis),'matches':len(mism)==0,'mismatches':mism[:5]})
        final=frames[-1]; mask=final.masked_positions(); rmin=min(r for r,c in mask); rmax=max(r for r,c in mask); cmin=min(c for r,c in mask); cmax=max(c for r,c in mask)
        choices=mfp[-1]['data'].get('choices',[])
        match=[]
        for ci,ch in enumerate(choices):
            chg=GridObservation.from_runner_rows(ch); ok=(chg.height==rmax-rmin+1 and chg.width==cmax-cmin+1 and all(chg.cells[r-rmin][c-cmin]==g.cells[r][c] for r in range(rmin,rmax+1) for c in range(cmin,cmax+1) if final.cells[r][c]==MASKED))
            if ok: match.append(ci)
        continuous['predicted_choice_matching']=match; continuous['predicted_choice']=match[0] if len(match)==1 else None; continuous['mask_bbox']=[rmin,rmax,cmin,cmax]; continuous['final_predicted_grid_objects']={}
        for r in range(16):
            for c in range(16):
                v=g.cells[r][c]
                if v not in (EMPTY,MASKED,UNKNOWN): continuous['final_predicted_grid_objects'].setdefault(v,[]).append([r,c])
    # synthetic asymmetric fixture for conventions + selective rule transfer
    syn_ok=True
    # runner click row!=col via frozen phase37.grid
    from phase37.fixtures import board_fixture,movement_fixture,masked_fixture
    bf=board_fixture(); mf=movement_fixture(); mf2=masked_fixture()
    # selective color fixture: different coords/color: 5x6, controlled green 2-cell vertical, purple static; learn from left/right/up/down at one start, predict fresh positions+edges
    H,W=6,6
    def board(gpos,ppos):
        rows=[[EMPTY for _ in range(W)] for _ in range(H)]
        for r,c in gpos: rows[r][c]='green'
        for r,c in ppos: rows[r][c]='purple'
        return GridObservation.from_rows(rows)
    syn_ev=[]; ppos=((4,5),); start=((2,2),(3,2))
    for act,(dr,dc) in [('left',(0,-1)),('right',(0,1)),('up',(-1,0)),('down',(1,0))]:
        g0=start; g1=tuple((r+dr,c+dc) for r,c in g0); syn_ev.append((board(g0,ppos),GridAction.move(act),board(g1,ppos)))
    for act,pos in [('left',((2,0),(3,0))),('right',((2,5),(3,5))),('up',((0,2),(1,2))),('down',((4,2),(5,2)))]:
        syn_ev.append((board(pos,ppos),GridAction.move(act),board(pos,ppos)))
    srules=fit_selective(syn_ev); srule=srules[0] if srules else None
    fresh=[(((2,1),(3,1)),['left','up']),(((4,2),(5,2)),['down','right']),(((0,3),(1,3)),['up','left'])]
    syn_pass=0
    for pos,acts in fresh:
        cur=pos; ok=True
        for act in acts:
            dr,dc={'left':(0,-1),'right':(0,1),'up':(-1,0),'down':(1,0)}[act]
            targets=tuple((r+dr,c+dc) for r,c in cur)
            expected=cur if any(not (0<=r<H and 0<=c<W) for r,c in targets) else targets
            g=board(cur,ppos); pred=srule.apply(g,GridAction.move(act)) if srule else None
            if pred is None or pred.cells!=board(expected,ppos).cells: ok=False; break
            cur=expected
        syn_pass+=int(ok)
    synthetic={'board_fixture_passed':bf['passed'],'movement_fixture_passed':mf['passed'],'masked_fixture_passed':mf2['passed'],'selective_rule_new_coords_colors_cases':len(fresh),'selective_rule_new_coords_colors_passed':syn_pass,'frozen_click_row_col_test':bf['details']['runner_click_row1_col3_maps_to_row1_col3']}
    out={'logs':{'source':str(LOG),'has_initial_observation':True,'has_10_interactive_post_action_observations':len(interactive)==10,'has_12_mfp_frames':len(mfp)==12,'has_final_choices':bool(mfp and mfp[-1]['data'] and 'choices' in mfp[-1]['data']),'candidate_descriptor_or_elimination_witness_in_saved_log':False,'limitations':'saved logs lack per-candidate descriptors/witnesses and per-evidence fit counts; reconstructed offline from frozen code; hidden answer/.sexp not accessed; no explicit world action beyond public action_took; clicks hit empty cells so click mechanism unresolved.'},
         'replay':replay,'exploration_transitions':explore_rows,'candidate_counts':{'nominal_without_cap':nominal,'nominal_survivors':big_surv,'nominal_eliminations':big_elim,'cap_MAX_CANDIDATES':old_cap,'capped_candidate_list':capped,'capped_eliminations':elim,'capped_survivors':surv,'first_failure_index_distribution':dict(first_fail),'per_evidence':per,'meaning_of_256':'256 = candidates retained in learner.candidates after product-generation cap MAX_CANDIDATES=256 (nominal product 512 truncated); all 256 were actually evaluated on evidence in fit(); none survived.'},
         'first_witness':witness,'mfp_timeline':mfp_trace_summary(mfp),'mfp_transition_diagnostics':transitions,'selective_color_diagnostic':selective,'selective_continuous_rollout':continuous,'synthetic_conventions_and_transfer':synthetic,
         'episode_boundary':{'exploration_initial_hash':init_grid.hash(),'mfp_frame0_hash':frames[0].hash(),'same_initial_board':init_grid.cells==frames[0].cells,'valid_to_simulate_from_mfp_frame0_with_learned_rules':init_grid.cells==frames[0].cells,'learner_does_not_carry_env_hidden_state_only_rules':True},
         'playback_check':{'typed_mfp_actions_from_prediction_record':json.loads((LOG.parent/'prediction_record.json').read_text())['typed_actions'],'step_commands_fed_to_grid_learner':0,'uses_public_action_took_for_transitions':True,'action_association':'action_took on frame t drives transition t-1 -> t; verified by loc4->loc5 right moving blue col4->5'}}
    (OUT/'analysis.json').write_text(json.dumps(out,indent=1,default=str))
    # representative trace
    (OUT/'traces'/'first_contradiction.json').write_text(json.dumps({'initial_grid_objects':{},'first_exploration_transition':explore_rows[0],'first_witness':witness,'candidate_counts':out['candidate_counts'],'selective_diagnostic':continuous},indent=1,default=str))
    print('REPLAY',json.dumps({k:replay[k] for k in ['trace_matches_recorded','final_exception','learner_evidence_len','candidate_list_len','survivors_len','eliminations_len']},indent=1))
    print('COUNTS',json.dumps(out['candidate_counts'],indent=1))
    print('WITNESS',json.dumps(witness,indent=1,default=str))
    print('SELECTIVE',json.dumps(selective,indent=1,default=str))
    print('CONTINUOUS',json.dumps({'predicted_choice':continuous['predicted_choice'],'matching':continuous['predicted_choice_matching'],'fits':all(x['matches'] for x in continuous['step_matches_visible']),'mismatch_steps':[x for x in continuous['step_matches_visible'] if not x['matches']]},indent=1))
    print('SYNTH',json.dumps(synthetic,indent=1)); print('TIMELINE',json.dumps([{k:r[k] for k in ['frame_index','video_location','public_transition_action','visible_cells','masked_cells','visible_objects']} for r in out['mfp_timeline']],indent=1,default=str))
if __name__=='__main__': main()

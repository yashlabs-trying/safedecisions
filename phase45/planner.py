"""Phase43 shared legal-action generation and diagnosis planner policies."""
from __future__ import annotations
from collections import deque
from phase37.grid import GridObservation,GridAction,EMPTY,MASKED
from phase45.contact import predict_step as simulate_bridge

def mismatch(g,goal,mask):
    return sum(1 for r in range(min(g.height,goal.height,len(mask))) for c in range(min(g.width,goal.width,len(mask[r]))) if mask[r][c] and g.cells[r][c]!=goal.cells[r][c])

def legal_actions(g,goal,mask,names,all_occupied_clicks=False):
    acts=[]
    for d in ('left','right','up','down'):
        if d in names: acts.append(GridAction.move(d))
    if 'noop' in names: acts.append(GridAction.noop())
    if any(n.startswith('click') for n in names):
        coords=[]
        for r in range(g.height):
            for c in range(g.width):
                mis=mask[r][c] and g.cells[r][c]!=goal.cells[r][c] if r<len(mask) and c<len(mask[r]) else False
                if mis or (all_occupied_clicks and g.cells[r][c] not in (EMPTY,MASKED,'wall')):
                    coords.append((r,c))
                    if not all_occupied_clicks and len(coords)>=12: break
            if not all_occupied_clicks and len(coords)>=12: break
        for r,c in coords: acts.append(GridAction.click(r,c))
    return acts

def centroid_action(cur,goal,names):
    best=None
    colors={cur.cells[r][c] for r in range(cur.height) for c in range(cur.width) if cur.cells[r][c] not in (EMPTY,MASKED)}|{goal.cells[r][c] for r in range(goal.height) for c in range(goal.width) if goal.cells[r][c] not in (EMPTY,MASKED)}
    for col in colors:
        cp=[(r,c) for r in range(cur.height) for c in range(cur.width) if cur.cells[r][c]==col]
        gp=[(r,c) for r in range(min(cur.height,goal.height)) for c in range(min(cur.width,goal.width)) if goal.cells[r][c]==col]
        if cp and gp:
            dr=sum(r for r,c in gp)/len(gp)-sum(r for r,c in cp)/len(cp); dc=sum(c for r,c in gp)/len(gp)-sum(c for r,c in cp)/len(cp)
            for nm,mag in [('down',dr),('up',-dr),('right',dc),('left',-dc)]:
                if mag>0 and nm in names and (best is None or mag>best[0]): best=(mag,'move_'+nm)
    return GridAction.move(best[1][5:]) if best else None

def choose_plan(mode,cur,goal,mask,names,survivors,max_actions_left):
    mis=mismatch(cur,goal,mask)
    acts=legal_actions(cur,goal,mask,names,all_occupied_clicks=(mode=='revision'))
    info={'initial_mismatch':mis,'actions_legal':len(acts),'method':'none','nodes':0,'dups':0,'limit':None,'first_mismatch':None,'best_mismatch':mis,'path':None}
    # scripted local mode handled by harness; model actions
    if survivors and acts and mis>0:
        rule=survivors[0]
        if mode=='greedy':
            best=None
            for a in acts:
                pms=[]
                for rr in survivors:
                    try: pms.append(mismatch(simulate_bridge(rr,cur,[a],horizon=1)[-1],goal,mask))
                    except Exception: pass
                if not pms: continue
                nm=min(pms)
                if best is None or nm<best[0]: best=(nm,a)
            if best and best[0]<mis:
                info.update(method='greedy_model',best_mismatch=best[0],model_rules=len(survivors)); return best[1],info
        else:
            depth=5 if mode=='revision' else 3; node_limit=1500 if mode=='revision' else 400
            q=deque([(cur,[],set())]); seen={(cur.hash(),())}; nodes=dups=0; found=None; stopped=None
            while q and nodes<node_limit:
                g,path,latent=q.popleft(); nodes+=1
                mg=mismatch(g,goal,mask)
                if mg==0 and path: found=path; break
                if len(path)>=depth: continue
                for a in acts:
                    if mode=='frozen' and path and a.kind=='noop': continue
                    try: ng=simulate_bridge(rule,g,[a],horizon=1)[-1]
                    except Exception: continue
                    nm=mismatch(ng,goal,mask)
                    # FROZEN BUG: prunes every non-goal progression after path length>=1
                    if mode=='frozen' and path and nm>=mismatch(g,goal,mask): continue
                    # no mismatch-based pruning in revision: prune only repeated grid states (latent absent in language)
                    key=(ng.hash(),())
                    if key in seen: dups+=1; continue
                    seen.add(key); q.append((ng,path+[a],latent))
            if not q and nodes>=node_limit: stopped='node_limit'
            elif nodes>=node_limit: stopped='node_limit'
            info.update(nodes=nodes,dups=dups,limit=stopped,method='model_bfs')
            if found:
                info.update(method='model_bfs',path=[a.text for a in found],best_mismatch=0); return found[0],info
    # same fallback heuristic for both policies when model cannot supply a prediction
    if mis>0:
        a=centroid_action(cur,goal,names)
        if a is not None:
            info['method']='heuristic_centroid'; return a,info
    return None,info

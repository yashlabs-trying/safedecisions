"""Fresh sealed Phase26 selection benchmark instances (30 new-seed instances of 10 mechanism kinds)."""
from __future__ import annotations
import copy, random
from phase17.interaction import GenericEnvironment
SPECS=[]
def add(eid,kind,cat,level,split,roles,initial,obs_n,params,scope):
    SPECS.append({"suite":"sealed26","id":eid,"kind":kind,"category":cat,"level":level,"split":split,
                  "roles":list(roles),"initial":tuple(initial),"observe_n":obs_n,"params":dict(params),
                  "hidden_scope":scope=="hidden","control":scope=="control","ambiguous":scope=="ambiguous",
                  "seed":2600000+len(SPECS)*127+sum(ord(c) for c in eid)})
def _step(kind,s,role,p,rng):
    if kind=="audit_linear_control":
        x,v=s; maps=p["maps"]; m=maps.get(role)
        if not m: return s,False
        ax,bx,cx,av,bv,cv=m
        return ((ax*x+bx*v+cx)%41,(av*x+bv*v+cv)%41),True
    if kind=="audit_counter_threshold":
        v,h=s; K=p["K"]
        if role=="add": return (v+1,min(K,h+1)),True
        if role=="fire":
            if h>=K: return (v+p["bonus"],0),True
            return s,False
        if role=="reset": return (0,0),True
        return s,False
    if kind=="audit_timer_cooldown":
        v,active,timer,rate=s
        if role=="start": return (v,True,p["delay"],rate),True
        if role=="tick":
            if active and timer>0:
                nt=timer-1
                if nt==0: return (v+p["bonus"],False,0,rate),True
                return (v,True,nt,rate),True
            return s,True
        if role=="charge": return (v+(2 if active else 1),active,timer,rate),True
        if role=="reset": return (0,False,0,1),True
        return s,False
    if kind=="audit_two_counters_coupled":
        v,a,b=s; K,L=p["K"],p["L"]
        if role=="prod": return (v,min(K,a+1),b),True
        if role=="consume":
            if a>0:
                nb=min(L,b+1); return (v+(1 if nb>=L else 0),a-1,nb),True
            return s,False
        if role=="flush": return (v,0,0),True
        return s,False
    if kind=="audit_guarded_permission":
        v,owner,admin=s
        if role=="claim": return (v,not owner,admin),True
        if role=="promote":
            if owner and not admin: return (v,owner,True),True
            return s,False
        if role=="write":
            if owner or admin: return (v+1,owner,admin),True
            return s,False
        return s,False
    if kind=="audit_fsm_arbitrary":
        v,m=s; K=p["mod"]; mp=p["map"]
        if role=="alpha": return (v,(m*3+1)%K),True
        if role=="beta": return (v,mp[m%K]),True
        if role=="probe":
            if m in p["accept_states"]: return (v+1,m),True
            return s,False
        return s,False
    if kind=="audit_queue_retry":
        v,q,pending,timer=s
        if role=="enqueue":
            if q<p["cap"]: return (v,q+1,pending,timer),True
            return s,False
        if role=="process":
            if q>0 and not pending: return (v,q-1,True,p["delay"]),True
            return s,False
        if role=="tick":
            if pending and timer>0:
                if timer==1: return (v+p["bonus"],q,False,0),True
                return (v,q,True,timer-1),True
            return s,True
        if role=="reset": return (0,0,False,0),True
        return s,False
    if kind=="audit_transactional":
        a,b,c=s
        if role=="insert1":
            if 1 in (a,b,c): return s,False
            for i,x in enumerate((a,b,c)):
                if x==0:
                    arr=[a,b,c]; arr[i]=1; return tuple(arr),True
            return s,False
        if role=="insert2":
            if 2 in (a,b,c): return s,False
            for i,x in enumerate((a,b,c)):
                if x==0:
                    arr=[a,b,c]; arr[i]=2; return tuple(arr),True
            return s,False
        if role=="delete1":
            if 1 in (a,b,c): return tuple(0 if x==1 else x for x in (a,b,c)),True
            return s,False
        if role=="rollback": return (0,0,0),True
        return s,False
    if kind=="audit_stochastic_gate":
        v=s[0]
        if role=="try": return ((v+1,),True) if rng.random()<p["prob"] else (s,False)
        if role=="poke": return ((max(0,v-1),),True) if v>0 else (s,False)
        if role=="reset": return ((0,),True)
        return s,False
    if kind=="audit_outside_nonlinear":
        x,v=s
        if role=="step": return ((x+v+(x*v)%7)%29,(v-x+(v*v)%5)%29),True
        if role=="reverse": return ((x*3-v)%29,(v*5+x)%29),True
        if role=="reset": return (0,0),True
        return s,False
    raise ValueError(kind)
KINDS={
 "audit_linear_control":("math_control",2,"control",["impulse","kick","reset"],2),
 "audit_counter_threshold":("hidden_counter",3,"hidden",["add","fire","reset"],1),
 "audit_timer_cooldown":("hidden_timer_hybrid",3,"hidden",["start","tick","charge","reset"],1),
 "audit_two_counters_coupled":("coupled_counters",4,"hidden",["prod","consume","flush"],1),
 "audit_guarded_permission":("permissions",4,"hidden",["claim","promote","write"],1),
 "audit_fsm_arbitrary":("fsm_outside_grammar",4,"hidden",["alpha","beta","probe"],1),
 "audit_queue_retry":("queue_timer",4,"hidden",["enqueue","process","tick","reset"],1),
 "audit_transactional":("transactional_control",2,"control",["insert1","insert2","delete1","rollback"],3),
 "audit_stochastic_gate":("stochastic_ambiguous",5,"ambiguous",["try","poke","reset"],1),
 "audit_outside_nonlinear":("outside_nonlinear",4,"control",["step","reverse","reset"],2),
}
for k,(cat,lvl,scope,roles,obs) in KINDS.items():
    for vi in range(3):
        if k=="audit_linear_control":
            roles_=roles; maps={}
            for ri,r in enumerate(roles_):
                maps[r]=((vi+2)%2, 1, (vi+ri)%5-2, -1, 1, (vi*2+ri)%5-2)
            init=(vi,1-vi); params={"maps":maps}
        elif k=="audit_counter_threshold":
            init=(vi%2,vi); params={"K":2+vi,"bonus":1+vi%2}
        elif k=="audit_timer_cooldown":
            init=(vi%2,False,0,1) if vi<2 else (0,True,2,1); params={"delay":2+vi,"bonus":1+vi%2}
        elif k=="audit_two_counters_coupled":
            init=((vi,0,0) if vi==0 else ((0,1,0) if vi==1 else (0,0,1))); params={"K":2+vi%2,"L":3}
        elif k=="audit_guarded_permission":
            init=((0,False,False) if vi==0 else ((1,True,False) if vi==1 else (0,True,True)))
            params={}
        elif k=="audit_fsm_arbitrary":
            init=(vi%2,vi); params={"mod":4,"map":[(1,3,0,2),(2,0,3,1),(3,2,1,0)][vi],"accept_states":[vi%4,(vi+2)%4]}
        elif k=="audit_queue_retry":
            init=((0,0,False,0) if vi==0 else ((0,1,False,0) if vi==1 else (1,2,True,1)))
            params={"cap":2+vi%2,"delay":2+vi%2,"bonus":1+vi%2}
        elif k=="audit_transactional":
            init=((0,0,0) if vi==0 else ((1,2,0) if vi==1 else (2,0,1))); params={}
        elif k=="audit_stochastic_gate":
            init=(vi,); params={"prob":0.3+0.2*vi}
        else:
            init=(vi,1-vi); params={}
        split="dev" if vi<2 else "holdout"
        add(f"p26_{k}_{vi}",k,cat,lvl,split,roles,init,obs,params,scope)
def _labels(spec):
    rng=random.Random(spec["seed"]); labs=[]
    for _ in spec["roles"]:
        labs.append("".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))+str(rng.randrange(10)))
    rng.shuffle(labs)
    return labs,{l:r for l,r in zip(labs,spec["roles"])}
class AuditWorld(GenericEnvironment):
    capabilities={"inspect":True,"observe":True,"execute":True,"reset":True,"snapshot":True,"restore":True}
    def __init__(self,spec):
        self.spec=dict(spec); self.kind=spec["kind"]; self.params=dict(spec.get("params",{})); self._initial=tuple(spec["initial"]); self._observe_n=int(spec["observe_n"]); self._labels,self._roles=_labels(spec); self._rng=random.Random(spec["seed"]*7919+11)
    def initial(self): return self._initial
    def labels(self): return list(self._labels)
    def try_step(self,state,label):
        role=self._roles.get(label)
        if role is None: return tuple(state),False
        nxt,ok=_step(self.kind,tuple(state),role,self.params,self._rng)
        return (tuple(state),False) if not ok else (tuple(nxt),True)
    def reward(self,state): return 0
    def terminated(self,state): return False
    def invariants(self,state): return ()
    def observe_state(self,state): return tuple(state[:self._observe_n])
    def metadata(self): return {"n_labels":len(self._labels)}
def make_world(eid):
    for s in SPECS:
        if s["id"]==eid: return AuditWorld(dict(s))
    raise KeyError(eid)
def manifest():
    from collections import Counter
    return {"benchmark":"phase25q_audit_30","environment_count":len(SPECS),"categories":dict(Counter(s["category"] for s in SPECS)),
            "scopes":{"hidden":sum(1 for s in SPECS if s["hidden_scope"]),"control":sum(1 for s in SPECS if s["control"]),"ambiguous":sum(1 for s in SPECS if s["ambiguous"])},
            "splits":dict(Counter(s["split"] for s in SPECS)),
            "environments":[{"id":s["id"],"kind":s["kind"],"category":s["category"],"level":s["level"],"split":s["split"],"hidden_scope":s["hidden_scope"],"control":s["control"],"ambiguous":s["ambiguous"],"observe_n":s["observe_n"],"n_full":len(s["initial"]),"seed":s["seed"]} for s in SPECS]}

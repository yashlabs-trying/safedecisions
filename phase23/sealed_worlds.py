"""Fresh Phase23 sealed benchmark: 24 new environments (12 kinds x dev/holdout), independent code.

Reduced sample from 100 target due experiment budget; mechanism diversity prioritized.
"""
from __future__ import annotations
import copy, random
from phase17.interaction import Counters, GenericEnvironment, Outcome
SPECS=[]
def add(eid,cat,split,kind,roles,init,obs_n,params=None):
    SPECS.append({"id":eid,"category":cat,"split":split,"kind":kind,"roles":list(roles),
                  "initial":tuple(init),"observe_n":obs_n,"params":dict(params or {}),
                  "seed":51000+len(SPECS)*47+sum(ord(c) for c in eid)})

def _step(kind,s,role,p,rng):
    if kind=="mono_timer_bonus":
        v,h=s
        if role=="add": return (v+1,h+1),True
        if role=="claim":
            if v>0: return (v+(1 if h>=3 else 0),0),True
            return s,False
        return s,False
    if kind=="countdown_delay":
        v,pending,timer=s
        if role=="start":
            if not pending: return (v,True,p["delay"]),True
            return s,False
        if role=="tick":
            if timer>0:
                nt=timer-1
                if nt==0: return (v+1,False,0),True
                return (v,pending,nt),True
            return s,True
        if role=="reset": return (0,False,0),True
        return s,False
    if kind=="coupled_counters_two":
        v,a,b=s
        if role=="prod":
            if a<3: return (v,a+1,b),True
            return s,False
        if role=="consume":
            if a>0:
                nb=min(4,b+1)
                return (v+(1 if nb>=3 else 0),a-1,nb),True
            return s,False
        if role=="flush": return (v,0,0),True
        return s,False
    if kind=="mod_piecewise":
        v,h=s
        if role=="rot": return (v,(h+1)%4),True
        if role=="emit":
            if h in (1,3): return (v+(h+1),h),True
            return s,False
        if role=="reset": return (0,0),True
        return s,False
    if kind=="multiresource":
        e,ore,ingot,on=s
        if role=="charge":
            if e<4: return (e+1,ore,ingot,on),True
            return s,False
        if role=="power":
            if not on and e>0: return (e-1,ore,ingot,True),True
            return s,False
        if role=="mine":
            if on and e>0: return (e-1,ore+1,ingot,on),True
            return s,False
        if role=="smelt":
            if on and ore>1: return (e,ore-2,ingot+1,on),True
            return s,False
        return s,False
    if kind=="rare_threshold":
        v,h=s
        if role=="step": return (v,min(4,h+1)),True
        if role=="fire":
            if h==4: return (v+2,0),True
            return s,False
        if role=="reset": return (0,0),True
        return s,False
    if kind=="hidden_fsm":
        v,m=s
        if role=="alpha": return (v,(m+1)%3),True
        if role=="beta": return (v,(0 if m==2 else 2)),True
        if role=="probe":
            if m==1: return (v+1,m),True
            return s,False
        return s,False
    if kind=="permission_inherit":
        v,owner,admin=s
        if role=="claim": return (v,(not owner),admin),True
        if role=="promote":
            if admin: return (v,owner,True),True
            return s,False
        if role=="write":
            if owner or admin: return (v+1,owner,admin),True
            return s,False
        return s,False
    if kind=="transactional_unique":
        a,b,c=s
        if role=="insert1":
            if 1 not in (a,b,c):
                for i,x in enumerate((a,b,c)):
                    if x==0:
                        if i==0: return (1,b,c),True
                        if i==1: return (a,1,c),True
                        return (a,b,1),True
            return s,False
        if role=="insert2":
            if 2 not in (a,b,c):
                for i,x in enumerate((a,b,c)):
                    if x==0:
                        if i==0: return (2,b,c),True
                        if i==1: return (a,2,c),True
                        return (a,b,2),True
            return s,False
        if role=="rollback": return (0,0,0),True
        return s,False
    if kind=="cooldown_history":
        v,last=s
        if role=="tap": return (v,1),True
        if role=="boost":
            if last==0: return (v+2,0),True
            return (v,0),True
        if role=="rest": return (v,0),True
        return s,False
    if kind=="stochastic_gate":
        v=s[0]
        if role=="try":
            if rng.random()<p["prob"]: return (v+1,),True
            return s,False
        if role=="poke": return (max(0,v-1),),True
        if role=="reset": return (0,),True
        return s,False
    if kind=="observable_counter":
        c=s[0]
        if role=="inc": return (c+1,),True
        if role=="dec": return (c-1,),True if c>0 else (s,False)
        if role=="reset": return (0,),True
        return s,False
    raise ValueError(kind)

# 12 kinds x 2 variants (dev/holdout): 24 envs
add("q_mono_dev","q_monotonic_counter","dev","mono_timer_bonus",["add","claim"],(0,0),1)
add("q_mono_ho","q_monotonic_counter","holdout","mono_timer_bonus",["inc","redeem"],(0,0),1)
add("q_timer_dev","q_timer_delayed","dev","countdown_delay",["start","tick","reset"],(0,False,0),1,{"delay":2})
add("q_timer_ho","q_timer_delayed","holdout","countdown_delay",["arm","tick","reset"],(0,False,0),1,{"delay":3})
add("q_coupled_dev","q_interacting","dev","coupled_counters_two",["prod","consume","flush"],(0,0,0),1)
add("q_coupled_ho","q_interacting","holdout","coupled_counters_two",["make","take","clear"],(0,1,0),1)
add("q_mod_dev","q_modular_piecewise","dev","mod_piecewise",["rot","emit","reset"],(0,0),1)
add("q_mod_ho","q_modular_piecewise","holdout","mod_piecewise",["turn","emit","reset"],(0,0),1)
add("q_res_dev","q_multiresource","dev","multiresource",["charge","power","mine","smelt"],(2,0,0,False),4)
add("q_res_ho","q_multiresource","holdout","multiresource",["charge","power","mine","smelt"],(3,1,0,False),4)
add("q_rare_dev","q_rare_threshold","dev","rare_threshold",["step","fire","reset"],(0,0),1)
add("q_rare_ho","q_rare_threshold","holdout","rare_threshold",["step","fire","reset"],(0,2),1)
add("q_fsm_dev","q_hidden_state_machine","dev","hidden_fsm",["alpha","beta","probe"],(0,0),1)
add("q_fsm_ho","q_hidden_state_machine","holdout","hidden_fsm",["alpha","beta","probe"],(0,1),1)
add("q_perm_dev","q_permission_inheritance","dev","permission_inherit",["claim","promote","write"],(0,False,True),1)
add("q_perm_ho","q_permission_inheritance","holdout","permission_inherit",["claim","promote","write"],(0,False,False),1)
add("q_txn_dev","q_transactional_unique","dev","transactional_unique",["insert1","insert2","rollback"],(0,0,0),3)
add("q_txn_ho","q_transactional_unique","holdout","transactional_unique",["insert1","insert2","rollback"],(0,0,0),3)
add("q_cool_dev","q_history_cooldown","dev","cooldown_history",["tap","boost","rest"],(0,0),1)
add("q_cool_ho","q_history_cooldown","holdout","cooldown_history",["tap","boost","rest"],(0,1),1)
add("q_amb_dev","q_stochastic_ambiguous","dev","stochastic_gate",["try","poke","reset"],(0,),1,{"prob":0.5})
add("q_amb_ho","q_stochastic_ambiguous","holdout","stochastic_gate",["try","poke","reset"],(0,),1,{"prob":0.35})
add("q_ctrl_dev","q_negative_control","dev","observable_counter",["inc","dec","reset"],(0,),1)
add("q_ctrl_ho","q_negative_control","holdout","observable_counter",["inc","dec","reset"],(0,),1)

def _labels(spec):
    rng=random.Random(spec["seed"]); labels=[]
    for i,role in enumerate(spec["roles"]):
        token="".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4)); labels.append(f"{token}{i}")
    rng.shuffle(labels)
    return labels,{lab:role for lab,role in zip(labels,spec["roles"])}

class SealedWorld(GenericEnvironment):
    capabilities={"inspect":True,"observe":True,"execute":True,"reset":True,"snapshot":True,"restore":True}
    def __init__(self,spec):
        self.spec=spec; self.kind=spec["kind"]; self.params=dict(spec["params"])
        self._initial=tuple(spec["initial"]); self._observe_n=spec["observe_n"]
        self._labels,self._role_by_label=_labels(spec); self._rng=random.Random(spec["seed"]*7919+7)
    def initial(self): return self._initial
    def labels(self): return list(self._labels)
    def try_step(self,state,label):
        role=self._role_by_label.get(label)
        if role is None: return tuple(state),False
        return _step(self.kind,tuple(state),role,self.params,self._rng)
    def reward(self,state): return 0
    def terminated(self,state): return False
    def invariants(self,state): return ()
    def observe_state(self,state): return tuple(state[:self._observe_n])
    def metadata(self): return {"capabilities":dict(self.capabilities),"n_labels":len(self._labels)}

def make_world(eid):
    for s in SPECS:
        if s["id"]==eid: return SealedWorld(dict(s))
    raise KeyError(eid)
def get_spec(eid):
    for s in SPECS:
        if s["id"]==eid: return dict(s)
    raise KeyError(eid)
def manifest():
    return {"benchmark":"phase23_sealed_24","environment_count":len(SPECS),
            "environments":[{"id":s["id"],"category":s["category"],"split":s["split"],
                             "action_ids":make_world(s["id"]).labels(),"n_actions":len(s["roles"]),
                             "n_observed":s["observe_n"],"n_full":len(s["initial"])} for s in SPECS]}

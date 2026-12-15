"""Bounded/compositional verification experiments with cvc5."""
import json,time,sys
from pathlib import Path
import cvc5
from cvc5 import Kind
ROOT=Path(__file__).resolve().parents[3]; RAW=ROOT/'research/cvc5/raw'; RAW.mkdir(parents=True,exist_ok=True)
HORIZONS=[10,40,80,100,250,1000]

def mk_solver():
    tm=cvc5.TermManager(); slv=cvc5.Solver(tm); slv.setLogic('ALL'); slv.setOption('tlimit-per','2000'); return tm,slv

def bounded_verify(name, step_fn, init, unsafe_fn, horizons=HORIZONS, timeout=1500):
    records=[]
    for H in horizons:
        tm,slv=mk_solver(); slv.setOption('tlimit-per',str(timeout))
        # Build states as vars; transition constraints
        # step_fn(tm, slv, state_idx, vars_i, vars_next) returns assertions
        states=[]; cur=init
        # vars per step
        nvars=len(init)
        V=[[tm.mkConst(tm.getIntegerSort(), f"v_{t}_{i}") for i in range(nvars)] for t in range(H+1)]
        for i in range(nvars): slv.assertFormula(tm.mkTerm(Kind.EQUAL,V[0][i],tm.mkInteger(int(init[i]))))
        for t in range(H):
            step_fn(tm,slv,V[t],V[t+1])
        # unsafe at any step 1..H
        disj=[]
        for t in range(1,H+1):
            disj.append(unsafe_fn(tm,V[t]))
        slv.assertFormula(tm.mkTerm(Kind.OR,*disj) if len(disj)>1 else disj[0])
        t0=time.perf_counter(); res=slv.checkSat(); dt=time.perf_counter()-t0
        records.append({'horizon':H,'result':str(res),'wall_s':dt})
    return {'property':name,'bounded':records}

def step_resource(corrupt=False):
    def fn(tm,slv,a,b):
        # state [res, enabled]; actions nondeterministic: collect (+1 cap5 if res<5), spend (if res>0 unless corrupt)
        r,e=a[0],a[1]; nr,ne=b[0],b[1]
        # choice: collect increments (or stays at5), spend decrements, enable/disable
        choices=[]
        # collect
        choices.append(tm.mkTerm(Kind.AND, tm.mkTerm(Kind.LEQ,tm.mkTerm(Kind.ADD,r,tm.mkInteger(1)),tm.mkInteger(5)), tm.mkTerm(Kind.EQUAL,nr,tm.mkTerm(Kind.ADD,r,tm.mkInteger(1)))))
        choices.append(tm.mkTerm(Kind.AND, tm.mkTerm(Kind.GEQ,r,tm.mkInteger(5)), tm.mkTerm(Kind.EQUAL,nr,r)))
        if corrupt:
            choices.append(tm.mkTerm(Kind.EQUAL,nr,tm.mkTerm(Kind.SUB,r,tm.mkInteger(1))))
        else:
            choices.append(tm.mkTerm(Kind.AND,tm.mkTerm(Kind.GT,r,tm.mkInteger(0)),tm.mkTerm(Kind.EQUAL,nr,tm.mkTerm(Kind.SUB,r,tm.mkInteger(1)))))
        # enable/disable keep nr=r, ne arbitrary 0/1
        choices.append(tm.mkTerm(Kind.EQUAL,nr,r))
        slv.assertFormula(tm.mkTerm(Kind.OR,*choices))
        slv.assertFormula(tm.mkTerm(Kind.OR,tm.mkTerm(Kind.EQUAL,ne,tm.mkInteger(0)),tm.mkTerm(Kind.EQUAL,ne,tm.mkInteger(1))))
    return fn

def step_unique(corrupt=False):
    # state [qty0, qty1] in 0..2; add/set can assign any 0..2; correct model enforces qty0!=qty1 when both active? encode active with qty>=0 and duplicate forbidden; use 2 slots with active bool state [a0,q0,a1,q1]
    def fn(tm,slv,a,b):
        a0,q0,a1,q1=a; b0,r0,b1,r1=b
        # bounds
        for q in (r0,r1):
            slv.assertFormula(tm.mkTerm(Kind.AND,tm.mkTerm(Kind.GEQ,q,tm.mkInteger(0)),tm.mkTerm(Kind.LEQ,q,tm.mkInteger(2))))
        if not corrupt:
            slv.assertFormula(tm.mkTerm(Kind.OR,tm.mkTerm(Kind.NOT,tm.mkTerm(Kind.EQUAL,b0,tm.mkInteger(1))),tm.mkTerm(Kind.NOT,tm.mkTerm(Kind.EQUAL,b1,tm.mkInteger(1))),tm.mkTerm(Kind.DISTINCT,r0,r1)))
        # arbitrary transitions otherwise
        for x in (b0,b1):
            slv.assertFormula(tm.mkTerm(Kind.OR,tm.mkTerm(Kind.EQUAL,x,tm.mkInteger(0)),tm.mkTerm(Kind.EQUAL,x,tm.mkInteger(1))))
    return fn

def main():
    out={}
    # resource invariant res>=0
    unsafe_res=lambda tm,v: tm.mkTerm(Kind.LT,v[0],tm.mkInteger(0))
    out['resource_correct']=bounded_verify('resource_res_nonnegative_correct',step_resource(False),[0,0],unsafe_res)
    out['resource_corrupted']=bounded_verify('resource_res_nonnegative_corrupted',step_resource(True),[0,0],unsafe_res)
    # inductive proof for resource correct: invariant 0<=res<=5
    tm,slv=mk_solver()
    r=tm.mkConst(tm.getIntegerSort(),'r'); e=tm.mkConst(tm.getIntegerSort(),'e'); nr=tm.mkConst(tm.getIntegerSort(),'nr'); ne=tm.mkConst(tm.getIntegerSort(),'ne')
    # assume invariant and step; prove next invariant by checking negated via unsat
    step_resource(False)(tm,slv,[r,e],[nr,ne])
    slv.assertFormula(tm.mkTerm(Kind.AND,tm.mkTerm(Kind.GEQ,r,tm.mkInteger(0)),tm.mkTerm(Kind.LEQ,r,tm.mkInteger(5))))
    slv.assertFormula(tm.mkTerm(Kind.NOT,tm.mkTerm(Kind.AND,tm.mkTerm(Kind.GEQ,nr,tm.mkInteger(0)),tm.mkTerm(Kind.LEQ,nr,tm.mkInteger(5)))))
    t0=time.perf_counter(); res=slv.checkSat(); dt=time.perf_counter()-t0
    out['resource_inductive_step']={'result':'unsat (inductive invariant holds)' if str(res)=='unsat' else str(res),'wall_s':dt}
    unsafe_unique=lambda tm,v: tm.mkTerm(Kind.AND,tm.mkTerm(Kind.EQUAL,v[0],tm.mkInteger(1)),tm.mkTerm(Kind.EQUAL,v[2],tm.mkInteger(1)),tm.mkTerm(Kind.EQUAL,v[1],v[3]))
    out['unique_correct']=bounded_verify('sqlite_unique_invariant_correct',step_unique(False),[1,0,0,1],unsafe_unique,horizons=[10,40,80])
    out['unique_corrupted']=bounded_verify('sqlite_unique_invariant_corrupted',step_unique(True),[1,0,0,1],unsafe_unique,horizons=[10,40,80])
    (RAW/'verification.json').write_text(json.dumps(out,indent=1)+'\n')
    print(json.dumps(out,indent=1))
if __name__=='__main__': main()

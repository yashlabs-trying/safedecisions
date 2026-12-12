"""Optional integer-cost allocation for trusted local inputs. No native dependency."""
import json
from graphlib import TopologicalSorter, CycleError
import sys


def allocate(req):
    if type(req)!=dict or set(req)-{"cost","capacity","demand","dependencies"}:
        raise ValueError("unsupported constraints")
    cost=req.get("cost")
    cap=req.get("capacity")
    if not all(type(x)==list and 1<=len(x)<=512 for x in (cost,cap)):
        raise ValueError("expected 1..512 jobs and slots")
    n,m=len(cost),len(cap)
    if any(type(r)!=list or len(r)!=m for r in cost):
        raise ValueError("cost matrix shape")
    def valid(x):
        return type(x)==int and 0<=x<=10**6
    if any(x is not None and not valid(x) for r in cost for x in r):
        raise ValueError("cost must be null or a bounded nonnegative integer")
    demand=req.get("demand",[[1] for _ in cost])
    if "demand" not in req:
        cap=[[x] for x in cap]
    if type(demand)!=list or len(demand)!=n or type(cap[0])!=list or not 1<=len(cap[0])<=8:
        raise ValueError("resource shape")
    d=len(cap[0])
    if any(type(row)!=list or len(row)!=d or not all(map(valid,row)) for row in cap+demand):
        raise ValueError("invalid capacity or consumption")
    deps=req.get("dependencies",[[] for _ in cost])
    if type(deps)!=list or len(deps)!=n or any(type(row)!=list or len(row)>n or
        any(type(k)!=int or not 0<=k<n for k in row) for row in deps):
        raise ValueError("dependency indices")
    def result(route,status,**extra):
        return dict(version=1,algorithm=route,status=status,**extra)
    try:
        order=list(TopologicalSorter(dict(enumerate(deps))).static_order())
    except CycleError:
        return result("topological","PROVEN_INFEASIBLE")
    edges=[(i,j,c) for i,row in enumerate(cost) for j,c in enumerate(row) if c is not None]
    unit=all(x==[1] for x in demand)
    if any(all(x is None for x in row) for row in cost):
        return result("empty_row","PROVEN_INFEASIBLE")
    if unit and n==m and all(c==[1] for c in cap):
        from ortools.graph.python.linear_sum_assignment import SimpleLinearSumAssignment
        solver=SimpleLinearSumAssignment()
        for i,j,c in edges:
            solver.add_arc_with_cost(i,j,c)
        status=solver.solve()
        route="linear_sum_assignment"
        if status==solver.INFEASIBLE:
            return result(route,"PROVEN_INFEASIBLE")
        if status!=solver.OPTIMAL:
            return result(route,"UNKNOWN")
        chosen=[solver.right_mate(i) for i in range(n)]
        objective=solver.optimal_cost()
    elif unit:
        from ortools.graph.python.min_cost_flow import SimpleMinCostFlow
        solver=SimpleMinCostFlow()
        sink=n+m
        for i,j,c in edges:
            solver.add_arc_with_capacity_and_unit_cost(i,n+j,1,c)
        for i in range(n):
            solver.set_node_supply(i,1)
        for j,(limit,) in enumerate(cap):
            solver.add_arc_with_capacity_and_unit_cost(n+j,sink,limit,0)
        solver.set_node_supply(sink,-n)
        status=solver.solve()
        route="min_cost_flow"
        if status==solver.INFEASIBLE:
            return result(route,"PROVEN_INFEASIBLE")
        if status!=solver.OPTIMAL:
            return result(route,"UNKNOWN")
        chosen=[None]*n
        for a,(i,j,_) in enumerate(edges):
            if solver.flow(a):
                chosen[i]=j
        objective=solver.optimal_cost()
    else:
        from ortools.sat.python import cp_model
        route="cp_sat"
        model=cp_model.CpModel()
        x={(i,j):model.new_bool_var("") for i,j,_ in edges}
        for i in range(n):
            model.add_exactly_one(x[i,j] for j in range(m) if (i,j) in x)
        for j in range(m):
            for k in range(d):
                model.add(sum(demand[i][k]*x[i,j] for i in range(n) if (i,j) in x)<=cap[j][k])
        model.minimize(sum(c*x[i,j] for i,j,c in edges))
        solver=cp_model.CpSolver()
        solver.parameters.num_workers=1
        solver.parameters.max_time_in_seconds=2
        status=solver.solve(model)
        if status==cp_model.INFEASIBLE:
            return result(route,"PROVEN_INFEASIBLE")
        if status!=cp_model.OPTIMAL:
            return result(route,"UNKNOWN")
        chosen=[next(j for j in range(m) if (i,j) in x and solver.value(x[i,j])) for i in range(n)]
        objective=int(solver.objective_value)
    # Check the returned witness independently of the model builder.
    used=[[0]*d for _ in cap]
    total=0
    visited=set()
    for i in order:
        j=chosen[i]
        if j is None or not 0<=j<m or cost[i][j] is None or not visited.issuperset(deps[i]):
            return result(route,"VERIFICATION_FAILURE")
        visited.add(i)
        total+=cost[i][j]
        for k in range(d):
            used[j][k]+=demand[i][k]
            if used[j][k]>cap[j][k]:
                return result(route,"VERIFICATION_FAILURE")
    if total!=objective:
        return result(route,"VERIFICATION_FAILURE")
    return result(route,"VERIFIED_SUCCESS",assignment=chosen,order=order,cost=total)


if __name__=="__main__":
    try:
        text=sys.stdin.read(4_000_001)
        if len(text)>4_000_000:
            raise ValueError("input exceeds character limit")
        print(json.dumps(allocate(json.loads(text))))
    except (ValueError,TypeError,RecursionError,ImportError) as e:
        print(json.dumps(dict(version=1,status="UNSUPPORTED",reason=str(e)[:160])))

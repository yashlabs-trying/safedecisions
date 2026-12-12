from ortools.sat.python import cp_model

m = cp_model.CpModel()
x = m.NewIntVar(0, 3, "x")
y = m.NewIntVar(0, 3, "y")
m.Add(x + y <= 4)
m.Maximize(2 * x + y)
s = cp_model.CpSolver()
st = s.Solve(m)
print(s.StatusName(st), s.Value(x), s.Value(y), s.ObjectiveValue())

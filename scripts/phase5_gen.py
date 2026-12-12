import sys, json
sys.path.insert(0, "scripts")
import phase5_common as p

d, s = p.build_tasks()
m = p.write_specs(d, s)
print(m["counts"])
print(d[0]["id"], d[0]["feasible"], d[0]["n"], list(d[0]["deps"].items())[:3])
print(s[0]["id"], s[0]["difficulty"], s[0]["feasible"], s[0]["n"], s[0]["m"])
print(s[-1]["id"], s[-1]["difficulty"], s[-1]["feasible"], s[-1]["n"], s[-1]["m"])

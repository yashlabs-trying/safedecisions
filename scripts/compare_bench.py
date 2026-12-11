import json
import statistics
import sys

files = sys.argv[1:]
runs = [json.load(open(f)) for f in files]
base = runs[0]
opts = runs[1:]

for mode in ("local", "global", "global_int"):
    print("==", mode)
    for i in range(len(base[mode])):
        b = base[mode][i]
        vals = [r[mode][i]["inc_ms_per_step"] for r in opts]
        tps = [1000.0 / v for v in vals]
        print(
            f"n={b['n_entities']:>6} batch={b['batch']:>3} "
            f"base_tps={b['inc_transitions_per_sec']:>10.0f} "
            f"opt_tps=[{min(tps):.0f},{statistics.median(tps):.0f},{max(tps):.0f}] "
            f"x={statistics.median(tps)/max(b['inc_transitions_per_sec'],1e-9):.2f}"
        )

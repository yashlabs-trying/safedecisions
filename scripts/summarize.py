import json

with open("reports/raw_task_results.json") as f:
    d = json.load(f)
keys = ["tasks","planned","verified_safe","false_safe_observed","unknown",
        "no_plan_complete","no_plan_incomplete","mean_plan_length"]
print("TASK SUMMARY", {k: d.get(k) for k in keys})

with open("reports/raw_bench.json") as f:
    b = json.load(f)
for mode in ("local", "global"):
    print("==", mode)
    for r in b[mode]:
        print(
            f"n={r['n_entities']:>6} batch={r['batch']:>4} "
            f"ref_us={r['ref_ms_per_step']*1000:9.1f} inc_us={r['inc_ms_per_step']*1000:8.1f} "
            f"speedup={r['speedup']:6.2f}x inc_tps={r['inc_transitions_per_sec']:12.0f} "
            f"fork_us={r['fork_us']:6.2f} copy_us={r['full_copy_us']:7.2f} "
            f"mem_red={r['branch_memory_reduction']*100:5.1f}%"
        )

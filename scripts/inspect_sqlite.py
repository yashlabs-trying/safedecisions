import json

d = json.load(open("reports/phase1/raw/sqlite_results.json"))
for r in d["results"]:
    recs = r.get("fidelity", {}).get("records", [])
    bad = [f for f in recs if f["match_success"] is False]
    print(r["task"], "mismatches", len(bad), "of", len(recs))
    for f in bad[:10]:
        print("  ", f["action"], "| pred", f["predicted"], "| native", f["native_ok"], "|", f["native_error"])

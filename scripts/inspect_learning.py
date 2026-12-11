import json

d = json.load(open("reports/phase1/raw/action_learning.json"))
bad = [r for r in d["records"] if r["model_pred"] in ("SAFE", "UNSAFE")
       and (r["model_pred"] == "SAFE") != r["native_ok"]]
print("model mismatches", len(bad))
for r in bad:
    print("state", r["state"], r["action"], "model", r["model_pred"],
          "native", r["native_ok"], r["native_error"])

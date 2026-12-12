import json, sys
sys.path.insert(0, "scripts")
import phase5_common as p
t = p.make_task("p7_profile_500", "deploy", 500, 500, 9500)
open("reports/phase7/env/assign_500.json", "w").write(json.dumps(p.spec_for(t), indent=2))
print("written")

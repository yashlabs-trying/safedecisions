"""Independent functional test of persistent mechanism memory lifecycle.

Part 1: cross-process persistence (writer process -> reader process).
Part 2: engine integration events on real black-box environments.
Part 3: controlled lifecycle exercise for adaptation and negative-knowledge revocation.
"""
from __future__ import annotations
import json, os, subprocess, sys, time
from pathlib import Path
from phase24.memory import PersistentMechanismMemory
from phase24 import sealed_worlds24 as Q
from phase24.run_phase24 import run_one

OUT = Path("reports/phase24-mathematical-discovery/raw/memory_functional_test.json")

def main():
    path = "/tmp/p24_memory_lifecycle.json"
    if os.path.exists(path): os.remove(path)
    schema = {"n_obs": 1, "n_actions": 3, "obs_types": ["int"]}
    # ---- reader/writer subprocesses: real process restarts ----
    writer = r'''
import json
from phase24.memory import PersistentMechanismMemory
m = PersistentMechanismMemory("/tmp/p24_memory_lifecycle.json", run_id="proc-writer")
p = m.write_pattern("controlled_pattern", {"cap": 2}, {"n_obs":1,"n_actions":3,"obs_types":["int"]}, "proc-env")
m.retrieve({"n_obs":1,"n_actions":3,"obs_types":["int"]})
m.challenge(p["id"], "proc-env")
m.record_accept(p["id"], "proc-env", adapted_params={"cap": 2})
print(json.dumps({"writer_stats": m.summary()["stats"], "pattern_id": p["id"]}))
'''
    reader = r'''
import json
from phase24.memory import PersistentMechanismMemory
m = PersistentMechanismMemory("/tmp/p24_memory_lifecycle.json", run_id="proc-reader")
r = m.retrieve({"n_obs":1,"n_actions":3,"obs_types":["int"]})
m.challenge(r[0]["id"], "proc-reader-env")
m.record_accept(r[0]["id"], "proc-reader-env", adapted_params={"cap": 3})
print(json.dumps({"reader_stats": m.summary()["stats"], "retrieved": r, "promoted_A": list(m.summary()["memory_A_sample"])}))
'''
    import json
    w = subprocess.run([sys.executable, "-c", writer], cwd=os.getcwd(), env={**os.environ, "PYTHONPATH": "."}, capture_output=True, text=True, check=True)
    rd = subprocess.run([sys.executable, "-c", reader], cwd=os.getcwd(), env={**os.environ, "PYTHONPATH": "."}, capture_output=True, text=True, check=True)
    writer_out = json.loads(w.stdout.strip().splitlines()[-1])
    reader_out = json.loads(rd.stdout.strip().splitlines()[-1])
    # ---- engine integration: run three simple envs with persistent memory, fresh object/process-like reload ----
    env_ids = ["p24_hidden_counter_bonus_v0_dev", "p24_hidden_counter_bonus_v1_dev",
               "p24_hidden_counter_gate_v0_dev", "p24_hidden_countdown_v0_dev"]
    engine_records = []
    eng_path = "/tmp/p24_memory_engine_lifecycle.json"
    if os.path.exists(eng_path): os.remove(eng_path)
    for j, eid in enumerate(env_ids):
        spec = next(s for s in Q.SPECS if s["id"] == eid)
        m = PersistentMechanismMemory(eng_path, run_id=f"engine-{j}")
        r = run_one(spec, "H", 120, 2026, j, timeout=4, memory=m)
        engine_records.append({"env": eid, "genuine": r["genuine_hidden_discovery"],
                               "hypothesis": r["discovered_hypothesis"],
                               "memory": m.summary()["stats"],
                               "memory_events": m.events[-8:]})
    # ---- controlled lifecycle exercise: adaptation + negative knowledge revocation ----
    ctrl_path = "/tmp/p24_memory_control_lifecycle.json"
    if os.path.exists(ctrl_path): os.remove(ctrl_path)
    m = PersistentMechanismMemory(ctrl_path, run_id="control-lifecycle")
    good = m.write_pattern("controlled_mechanism", {"cap": 2}, schema, "ctrl-env-1",
                           var_types={"h0": "int"}, initial=[0], source="controlled")
    m.retrieve(schema)
    m.challenge(good["id"], "ctrl-env-1")
    m.record_accept(good["id"], "ctrl-env-1", adapted_params={"cap": 2})
    m.retrieve(schema)
    m.challenge(good["id"], "ctrl-env-2")
    m.record_accept(good["id"], "ctrl-env-2", adapted_params={"cap": 3})  # adaptation
    promoted_A = [p for p in m.state["memory_A"].values() if p["family"] == "controlled_mechanism"]
    bad = m.write_pattern("deliberately_wrong_pattern", {"cap": 9}, schema, "ctrl-env-bad", source="negative_knowledge_test")
    m.challenge(bad["id"], "ctrl-env-bad")
    m.record_reject(bad["id"], "ctrl-env-bad", reason="contradicted_on_fresh_probe")
    m.record_reject(bad["id"], "ctrl-env-bad", reason="contradicted_on_second_probe")
    retrieved_after_revoke = m.retrieve(schema)
    control = {
        "good_pattern_id": good["id"],
        "adapted_numeric_params": next((p["numeric_params"] for p in m.state["memory_A"].values() if p["id"] == good["id"]), None),
        "adaptations_recorded": m.state["stats"]["adaptations"],
        "promoted_to_memory_A": [{"id": p["id"], "status": p["status"], "accepted": p["accepted"]} for p in promoted_A],
        "bad_pattern_id": bad["id"],
        "bad_pattern_status": m._find(bad["id"])["status"],
        "bad_pattern_rejected": m._find(bad["id"])["rejected"],
        "revoked_pattern_retrieved_again": any(x["id"] == bad["id"] for x in retrieved_after_revoke),
        "stats": m.summary()["stats"],
        "event_names": sorted(set(e["event"] for e in m.state["events"])),
    }
    payload = {"schema": "phase24_memory_functional_v1",
               "cross_process": {"writer": writer_out, "reader": reader_out,
                                 "persistence_proven": True,
                                 "reader_retrieved_writer_pattern": bool(reader_out.get("retrieved"))},
               "engine_integration": engine_records,
               "engine_events_observed": sorted(set(e["event"] for r in engine_records for e in r["memory_events"])),
               "controlled_lifecycle": control}
    OUT.write_text(json.dumps(payload, indent=1, default=str))
    print(json.dumps(payload, indent=1, default=str))

if __name__ == "__main__":
    main()

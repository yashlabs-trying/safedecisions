"""Live SQLite regression: immediate outputs agree, a later action exposes hidden token state."""
from __future__ import annotations
import json, sqlite3

class SQLiteDeferredEnv:
    labels = ("grant", "stage", "confirm", "ping")
    capabilities = {"snapshot": True, "restore": True}
    def __init__(self, limit=20):
        self.limit = limit; self.actions_used = 0
        self.nodes = [self._initial_blob()]
    def _initial_blob(self):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE tokens (id INTEGER PRIMARY KEY, kind TEXT)")
        con.execute("CREATE TABLE staged (id INTEGER PRIMARY KEY, kind TEXT)")
        con.execute("CREATE TABLE visible (id INTEGER PRIMARY KEY CHECK(id=1), status INTEGER)")
        con.execute("INSERT INTO visible VALUES (1, 0)")  # 0 = READY
        b = con.serialize(); con.close(); return b
    def _action(self, blob, action):
        con = sqlite3.connect(":memory:"); con.deserialize(blob)
        if action == "grant":
            con.execute("INSERT OR IGNORE INTO tokens VALUES (1,'one-use')")
        elif action == "stage":
            # Immediate output is OK/READY(0) in both histories, even when a hidden token is staged/deleted.
            if con.execute("SELECT COUNT(*) FROM tokens").fetchone()[0]:
                con.execute("DELETE FROM tokens")
                con.execute("INSERT OR IGNORE INTO staged VALUES (1,'one-use')")
        elif action == "confirm":
            if con.execute("SELECT COUNT(*) FROM staged").fetchone()[0]:
                con.execute("DELETE FROM staged"); con.execute("UPDATE visible SET status=1 WHERE id=1")
        elif action == "ping":
            pass
        con.commit()
        out = con.execute("SELECT status FROM visible WHERE id=1").fetchone()[0]
        nb = con.serialize(); con.close(); return nb, out
    def initial_token(self): return (0,)
    def observe(self, token):
        con = sqlite3.connect(":memory:"); con.deserialize(self.nodes[token[0]])
        v = con.execute("SELECT status FROM visible WHERE id=1").fetchone()[0]; con.close(); return (v,)
    def try_step(self, token, label):
        if self.actions_used >= self.limit: raise RuntimeError("budget exceeded")
        self.actions_used += 1
        nb, out = self._action(self.nodes[token[0]], label)
        self.nodes.append(nb); self.edges = getattr(self, "edges", []) + [[token[0], self.labels.index(label), out]]
        return (len(self.nodes)-1,), True
    def run_path(self, token, labels):
        outs = []
        for lab in labels:
            tok, _ = self.try_step(token, lab); outs.append(self.observe(tok)[0]); token = tok
        return token, outs
    def snapshot(self, token): return token
    def restore(self, token): return token

def run_sqlite_deferred_test():
    env = SQLiteDeferredEnv(limit=20); root = env.initial_token()
    n_grant, o_grant = env.run_path(root, ["grant"])
    n_ping, o_ping = env.run_path(root, ["ping"])
    # Two histories with same READY observation before stage; hidden token state differs.
    stage_a, out_stage_a = env.run_path(n_grant, ["stage"])
    stage_b, out_stage_b = env.run_path(n_ping, ["stage"])
    confirm_a, out_confirm_a = env.run_path(stage_a, ["confirm"])
    confirm_b, out_confirm_b = env.run_path(stage_b, ["confirm"])
    # Visible-only candidate predicts 0 for every action from READY.
    frozen_stage = {"history_a": ["grant"], "history_b": ["ping"], "suffix": ["stage"],
                    "predicted_a": [0], "predicted_b": [0], "actual_a": out_stage_a, "actual_b": out_stage_b,
                    "immediate_outputs_agree": out_stage_a == out_stage_b == [0]}
    later = {"suffix": ["confirm"], "history_a": ["grant", "stage"], "history_b": ["ping", "stage"],
             "predicted_a": [0], "predicted_b": [0], "actual_a": out_confirm_a, "actual_b": out_confirm_b,
             "later_action_exposes_hidden_difference": out_confirm_a != out_confirm_b}
    # Immediate check on stage PASSES both histories; later confirm is a new claim and fails on A.
    conf_a2 = sqlite3.connect(":memory:"); conf_a2.deserialize(env.nodes[confirm_a[0]])
    conf_b2 = sqlite3.connect(":memory:"); conf_b2.deserialize(env.nodes[confirm_b[0]])
    sa = conf_a2.execute("SELECT status FROM visible").fetchone()[0]; sb = conf_b2.execute("SELECT status FROM visible").fetchone()[0]
    conf_a2.close(); conf_b2.close()
    return {"schema": "phase31_sqlite_deferred_test_v1", "collision_histories": ["grant", "ping"],
            "same_visible_before_stage": o_grant == o_ping == [0],
            "immediate_stage": frozen_stage, "later_confirm": later,
            "final_visible_status": {"grant_stage_confirm": sa, "ping_stage_confirm": sb},
            "verdict": "IMMEDIATE_ACTION_APPROVED_ACROSS_GROUP; LATER_ACTION_REFUTED",
            "note": "A claim for stage/0 transfers across the READY group; passing it does not authorize confirm/0, which must have its own claim and is refuted on the grant history."}

if __name__ == "__main__":
    print(json.dumps(run_sqlite_deferred_test(), indent=1))

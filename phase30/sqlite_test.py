"""Small live SQLite test: two histories show READY but hidden token changes consume outcome."""
from __future__ import annotations
import json, sqlite3, time
from pathlib import Path

class SQLiteTokenEnv:
    labels = ("grant", "consume", "ping", "reset")
    capabilities = {"snapshot": True, "restore": True}
    def __init__(self, limit=100):
        self.limit = limit
        self.nodes = [self._initial_blob()]
        self.edges = []
        self.actions_used = 0
    def _initial_blob(self):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE tokens (id INTEGER PRIMARY KEY, kind TEXT)")
        con.execute("CREATE TABLE visible (id INTEGER PRIMARY KEY CHECK(id=1), status INTEGER)")
        con.execute("INSERT INTO visible VALUES (1, 0)")  # 0 = READY
        blob = con.serialize(); con.close(); return blob
    def _run(self, blob, action):
        con = sqlite3.connect(":memory:"); con.deserialize(blob)
        if action == "grant":
            con.execute("INSERT OR IGNORE INTO tokens VALUES (1, 'one-use')")
        elif action == "consume":
            row = con.execute("SELECT COUNT(*) FROM tokens").fetchone()[0]
            if row:
                con.execute("DELETE FROM tokens")
                con.execute("UPDATE visible SET status=1 WHERE id=1")  # CONSUMED
        elif action == "ping":
            pass
        elif action == "reset":
            con.execute("DELETE FROM tokens")
            con.execute("UPDATE visible SET status=0 WHERE id=1")
        con.commit()
        out = con.execute("SELECT status FROM visible WHERE id=1").fetchone()[0]
        new_blob = con.serialize(); con.close()
        return new_blob, out
    def initial_token(self): return (0,)
    def observe(self, token):
        con = sqlite3.connect(":memory:"); con.deserialize(self.nodes[token[0]])
        v = con.execute("SELECT status FROM visible WHERE id=1").fetchone()[0]; con.close(); return (v,)
    def try_step(self, token, label):
        if self.actions_used >= self.limit: raise RuntimeError("budget exceeded")
        self.actions_used += 1
        blob, out = self._run(self.nodes[token[0]], label)
        self.nodes.append(blob); self.edges.append([token[0], self.labels.index(label), out])
        return (len(self.nodes)-1,), True
    def snapshot(self, token): return token
    def restore(self, token): return token
    def run_path(self, token, labels):
        outs = []
        for lab in labels:
            token, _ = self.try_step(token, lab); outs.append(self.observe(token)[0])
        return token, outs
    def history_outputs(self):
        # public observation trace for every created node
        return {i: self.observe((i,))[0] for i in range(len(self.nodes))}

def run_live_sqlite_test():
    env = SQLiteTokenEnv(limit=20)
    t0 = env.initial_token()
    # Two histories reaching the same visible READY observation; different hidden token states.
    n_grant, obs_grant = env.run_path(t0, ["grant"])
    n_ping, obs_ping = env.run_path(t0, ["ping"])
    collision = {"history_a": ["grant"], "history_b": ["ping"], "observations": [obs_grant[0], obs_ping[0]],
                 "same_visible": obs_grant == obs_ping, "tokens_free_snapshots": [n_grant[0], n_ping[0]]}
    # Frozen visible-only candidate predicts READY(0)/0 for consume from every history.
    def candidate_predict(history, suffix):
        # visible state is READY 0; candidate remembers only visible observation
        out = []
        for _ in suffix:
            out.append(0 if history != ["consume"] else 1)
        return out
    suffix = ["consume"]
    pred_a = candidate_predict(["grant"], suffix); pred_b = candidate_predict(["ping"], suffix)
    frozen = {"suffix": suffix, "predicted_a": pred_a, "predicted_b": pred_b, "recorded_before_execution": True}
    # Execute same suffix from both saved SQLite snapshots (restoring existing snapshots is free).
    # We branch from the already-created node tokens; new actions cost 1 each.
    tok_a, act_a = env.run_path((n_grant[0],), suffix)
    tok_b, act_b = env.run_path((n_ping[0],), suffix)
    pre_a = {"side": "A", "history": ["grant"], "suffix": suffix, "predicted": pred_a, "actual": act_a,
             "mismatch": pred_a != act_a}
    pre_b = {"side": "B", "history": ["ping"], "suffix": suffix, "predicted": pred_b, "actual": act_b,
             "mismatch": pred_b != act_b}
    verdict = "REFUTED" if pre_a["mismatch"] or pre_b["mismatch"] else "PASSED_TESTS"
    # Confirm SQLite tables really differ after consume.
    con_a = sqlite3.connect(":memory:"); con_a.deserialize(env.nodes[tok_a[0]])
    con_b = sqlite3.connect(":memory:"); con_b.deserialize(env.nodes[tok_b[0]])
    rows_a = con_a.execute("SELECT status, (SELECT COUNT(*) FROM tokens) FROM visible").fetchone()
    rows_b = con_b.execute("SELECT status, (SELECT COUNT(*) FROM tokens) FROM visible").fetchone()
    con_a.close(); con_b.close()
    return {"schema": "phase30_sqlite_live_test_v1", "database": "real in-memory SQLite database with actual SQL operations; serialize/deserialize snapshots free; actions charged",
            "actions_used": env.actions_used, "collision": collision, "frozen_prediction": frozen,
            "outcomes": [pre_a, pre_b], "verdict": verdict,
            "sqlite_final_states": {"A_after_consume": {"visible_status": rows_a[0], "tokens": rows_a[1]},
                                    "B_after_consume": {"visible_status": rows_b[0], "tokens": rows_b[1]}},
            "counterexample": pre_a if pre_a["mismatch"] else pre_b,
            "note": "Training hidden token vs no token produces identical READY observations; identical consume action differs (CONSUMED=1 vs READY=0), refuting visible-state-only candidate."}

if __name__ == "__main__":
    out = run_live_sqlite_test()
    print(json.dumps(out, indent=1))

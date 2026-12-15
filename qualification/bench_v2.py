"""Independent sealed benchmark V2 for Phase 17-Q qualification.

This file is NEW evaluation code on the research branch. It does not import or reuse
the Phase 15/17 environment generators (phase17/frozen_worlds.py or phase17/worlds.py).
It defines 120 deterministic environments across six categories, including actual
SQLite, filesystem and git execution, hidden latent state, dynamic changes and
mechanisms outside the Phase 17 compact rule grammar.
"""

from __future__ import annotations

import copy
import json
import math
import os
import random
import shutil
import sqlite3
import stat
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from phase17.interaction import Outcome, Counters as PhaseCounters

BENCH_SEED = 20261220
CATEGORIES = [
    ("familiar_structure", 20),
    ("unfamiliar_composition", 20),
    ("unseen_mechanisms", 30),
    ("hidden_latent", 20),
    ("dynamic_change", 15),
    ("real_software", 15),
]


def _tok(rng: random.Random, prefix: str = "op") -> str:
    return f"{prefix}_{rng.randrange(10**6):06d}"


class V2World:
    """One independent benchmark environment."""

    def __init__(self, spec: Dict[str, Any]):
        self.spec = spec
        self.env_id = spec["id"]
        self.category = spec["category"]
        self.kind = spec["kind"]
        self.seed = spec["seed"]
        self.params = dict(spec["params"])
        self.params["_rename_inv"] = {v: k for k, v in self.params.get("rename", {}).items()}
        self.rng_state = spec["seed"]

    # --------------------------------------------------------------- interface
    def initial_full(self) -> Tuple[Any, ...]:
        return tuple(self.params["initial_full"])

    def observe(self, full: Tuple[Any, ...]) -> Tuple[Any, ...]:
        return tuple(full)

    def labels(self) -> List[str]:
        return list(self.params["labels"])

    def step(self, full: Tuple[Any, ...], label: str) -> Tuple[Tuple[Any, ...], bool]:
        fn = getattr(self, f"_step_{self.kind}")
        return fn(tuple(full), label)

    def reward(self, full: Tuple[Any, ...]) -> Any:
        fn = getattr(self, f"_reward_{self.kind}", None)
        if fn is not None:
            return fn(tuple(full))
        return 0.0

    def terminated(self, full: Tuple[Any, ...]) -> bool:
        fn = getattr(self, f"_term_{self.kind}", None)
        return bool(fn(tuple(full))) if fn is not None else False

    def invariants(self, full: Tuple[Any, ...]) -> Tuple[bool, ...]:
        fn = getattr(self, f"_inv_{self.kind}", None)
        return tuple(bool(x) for x in fn(tuple(full))) if fn is not None else (True,)

    def _canon(self, a):
        return self.params.get("_rename_inv", {}).get(a, a)

    def source_text(self) -> str:
        return f"# Independent V2 benchmark environment kind={self.kind}\n# parameters are randomized by seed; transition rules are in the evaluator process.\n"

    def metadata(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "kind": self.kind,
            "n_observable": len(self.observe(self.initial_full())),
            "n_actions": len(self.labels()),
            "randomized_names": self.params.get("randomized", True),
        }

    # ---------------------------------------------------------- familiar structure
    def _step_dep_chain(self, s, a):
        n = self.params["n"]
        bits = list(s[:n])
        derived = s[n:]
        labels = self.params["labels"]
        idxmap = self.params["label_index"]
        deps = self.params["deps"]
        if a not in idxmap:
            return s, False
        i = idxmap[a]
        if bits[i]:
            return s, False
        if all(bits[d] for d in deps[i]):
            bits[i] = 1
            return tuple(bits) + (sum(bits),), True
        return s, False

    def _reward_dep_chain(self, s):
        return float(s[-1])

    def _inv_dep_chain(self, s):
        return (s[-1] >= 0,)

    def _step_counter_ops(self, s, a):
        x, y, total, diff = s
        p = self.params
        a = self._canon(a)
        if a == "inc_x":
            x = min(p["cap_x"], x + 1)
        elif a == "dec_x":
            if x <= 0:
                return s, False
            x -= 1
        elif a == "inc_y":
            y = min(p["cap_y"], y + 2)
        elif a == "dec_y":
            if y <= 0:
                return s, False
            y -= 1
        elif a == "swap":
            if x == y:
                return s, False
            x, y = y, min(p["cap_x"], x)
        elif a == "reset_x":
            if x == 0:
                return s, False
            x = 0
        else:
            return s, False
        return (x, y, x + y, x - y), True

    def _reward_counter_ops(self, s):
        return float(s[2])

    def _inv_counter_ops(self, s):
        return (s[0] >= 0 and s[1] >= 0,)

    def _step_resource_gate(self, s, a):
        res, enabled, spare, ready = s
        p = self.params
        a = self._canon(a)
        if a == "collect":
            res = min(p["cap"], res + 1)
        elif a == "spend":
            if res <= 0:
                return s, False
            res -= 1
        elif a == "enable":
            if enabled:
                return s, False
            enabled = 1
        elif a == "disable":
            if not enabled:
                return s, False
            enabled = 0
        elif a == "reserve":
            if res <= 0 or spare >= p["spare_cap"]:
                return s, False
            res -= 1; spare += 1
        elif a == "release":
            if spare <= 0:
                return s, False
            spare -= 1; res += 1
        else:
            return s, False
        return (res, enabled, spare, int(bool(enabled) and res > 0)), True

    def _reward_resource_gate(self, s):
        return float(s[3])

    def _inv_resource_gate(self, s):
        return (s[0] >= 0 and s[2] >= 0,)

    def _step_entity_permissions(self, s, a):
        n = self.params["n"]
        exists = list(s[:n]); sizes = list(s[n:2*n]); ro = list(s[2*n:3*n])
        total = s[-1]
        if ":" not in a:
            return s, False
        op, rest = a.split(":", 1)
        parts = rest.split(":")
        if len(parts) != 2:
            return s, False
        idx = int(parts[0]); val = int(parts[1])
        if not (0 <= idx < n):
            return s, False
        if op == "write":
            if exists[idx] and ro[idx]:
                return s, False
            if exists[idx]:
                sizes[idx] = min(self.params["cap"], sizes[idx] + val)
            else:
                exists[idx] = 1; sizes[idx] = min(self.params["cap"], val); ro[idx] = 0
        elif op == "chmod_ro":
            if not exists[idx]:
                return s, False
            ro[idx] = 1
        elif op == "chmod_rw":
            if not exists[idx]:
                return s, False
            ro[idx] = 0
        elif op == "delete":
            if not exists[idx]:
                return s, False
            exists[idx] = 0; sizes[idx] = 0; ro[idx] = 0
        else:
            return s, False
        out = tuple(exists + sizes + ro)
        return out + (sum(sizes),), True

    def _reward_entity_permissions(self, s):
        return float(s[-1])

    def _inv_entity_permissions(self, s):
        return (s[-1] >= 0,)

    # ---------------------------------------------------- unfamiliar composition
    def _step_coupled_counters(self, s, a):
        x, y, res, total, active = s
        p = self.params
        a = self._canon(a)
        if a == "inc_x":
            if res <= 0:
                return s, False
            x += 1; res -= 1
        elif a == "inc_y":
            if res <= 0 or y >= p["cap"]:
                return s, False
            y += 1; res -= 1
        elif a == "refill":
            res = min(p["res_cap"], res + 2)
        elif a == "transfer":
            if x <= 0 or y >= p["cap"] or not active:
                return s, False
            x -= 1; y += 1
        elif a == "toggle_active":
            active = 1 - active
        elif a == "drain_x":
            if x <= 0:
                return s, False
            x -= 1
        else:
            return s, False
        return (x, y, res, x + y + res, active), True

    def _reward_coupled_counters(self, s):
        return float(s[3])

    def _inv_coupled_counters(self, s):
        return (s[0] >= 0 and s[1] >= 0 and s[2] >= 0,)

    def _step_mode_routes(self, s, a):
        mode, x, y, parity = s
        p = self.params
        a = self._canon(a)
        if a == "toggle_mode":
            mode = 1 - mode
        elif a == "act_a":
            if mode:
                x = min(p["cap"], x + 1)
            else:
                y = 1 - y
        elif a == "act_b":
            if y:
                x = max(0, x - 2)
            else:
                x = min(p["cap"], x + 2)
        elif a == "reset":
            if x == 0 and y == 0:
                return s, False
            x = 0; y = 0
        else:
            return s, False
        parity = (x + y + mode) % 2
        return (mode, x, y, parity), True

    def _reward_mode_routes(self, s):
        return float(s[1])

    def _inv_mode_routes(self, s):
        return (s[1] >= 0,)

    def _step_cascade_gate(self, s, a):
        n = self.params["n"]
        bits = list(s[:n]); res = s[n]; count = s[n+1]
        p = self.params
        deps = p["deps"]
        idxmap = p["label_index"]
        if a in idxmap:
            i = idxmap[a]
            if bits[i]:
                return s, False
            if not all(bits[d] for d in deps[i]):
                return s, False
            if i == 0 and res <= 0:
                return s, False
            if i == 0:
                res -= 1
            bits[i] = 1
            return tuple(bits) + (res, sum(bits)), True
        if a == p["refill_label"]:
            res = min(p["res_cap"], res + 2)
            return tuple(bits) + (res, sum(bits)), True
        if a == p["reset_label"]:
            if sum(bits) == 0:
                return s, False
            bits = [0] * n
            return tuple(bits) + (res, 0), True
        return s, False

    def _reward_cascade_gate(self, s):
        return float(s[-1])

    def _inv_cascade_gate(self, s):
        return (s[self.params["n"]] >= 0,)

    def _step_threshold_alarm(self, s, a):
        level, pressure, alarm, threshold = s
        p = self.params
        a = self._canon(a)
        if a == "pump":
            level = min(p["cap"], level + 1); pressure = min(p["p_cap"], pressure + 1)
        elif a == "drain":
            if level <= 0:
                return s, False
            level -= 1
        elif a == "vent":
            if pressure < threshold:
                return s, False
            pressure = 0; level = max(0, level - 1)
        elif a == "raise_threshold":
            if threshold >= p["max_threshold"]:
                return s, False
            threshold += 1
        elif a == "lower_threshold":
            if threshold <= 1:
                return s, False
            threshold -= 1
        else:
            return s, False
        alarm = int(pressure >= threshold)
        return (level, pressure, alarm, threshold), True

    def _reward_threshold_alarm(self, s):
        return float(s[0])

    def _inv_threshold_alarm(self, s):
        return (s[0] >= 0 and s[1] >= 0,)

    def _step_two_stage_workflow(self, s, a):
        started, configured, validated, failed, runs, done = s
        p = self.params
        a = self._canon(a)
        if a == "start":
            if started:
                return s, False
            started = 1
        elif a == "configure":
            if not started or configured:
                return s, False
            configured = 1
        elif a == "validate":
            runs += 1
            if not started or not configured:
                return s, False
            if validated:
                return s, False
            validated = 1
        elif a == "fail":
            if failed:
                return s, False
            failed = 1; validated = 0
        elif a == "repair":
            if not failed:
                return s, False
            failed = 0
        elif a == "restart":
            if not started:
                return s, False
            started = 0; configured = 0; validated = 0; failed = 0
        else:
            return s, False
        done = int(bool(started and configured and validated and not failed))
        return (started, configured, validated, failed, runs, done), True

    def _reward_two_stage_workflow(self, s):
        return float(s[5])

    def _inv_two_stage_workflow(self, s):
        return (s[4] >= 0,)

    # --------------------------------------------------------- unseen mechanisms
    def _step_mod_advance(self, s, a):
        x, y = s
        p = self.params
        if a == p["reset_label"]:
            if x == 0:
                return s, False
            return (0, y), True
        if a.startswith(p["adv_prefix"]):
            k = int(a.split("_")[-1])
            x = (x + k) % p["mod"]
            y = (y + 1) % p["mod2"]
            return (x, y), True
        if a == p["swap_label"]:
            if x == y:
                return s, False
            return (y, x), True
        return s, False

    def _reward_mod_advance(self, s):
        return float(s[0])

    def _inv_mod_advance(self, s):
        return (0 <= s[0] < self.params["mod"] and 0 <= s[1] < self.params["mod2"],)

    def _step_square_nonlinear(self, s, a):
        x, y, mode = s
        p = self.params
        a = self._canon(a)
        if a == "square":
            x = min(p["cap"], x * x)
        elif a == "double":
            x = min(p["cap"], 2 * x)
        elif a == "inc":
            x = min(p["cap"], x + 1)
        elif a == "y_bump":
            y = min(p["cap_y"], y + x)
        elif a == "toggle":
            mode = 1 - mode
        elif a == "reset":
            if x == 0 and y == 0:
                return s, False
            x = 0; y = 0
        else:
            return s, False
        return (x, y, mode), True

    def _reward_square_nonlinear(self, s):
        return float(s[0])

    def _inv_square_nonlinear(self, s):
        return (s[0] >= 0 and s[1] >= 0,)

    def _step_rare_exception(self, s, a):
        x, y, count = s
        p = self.params
        if a == p["inc_label"]:
            x += 1
            if x > p["cap"]:
                x = 0
            y += 1
            count += 1
            if count % p["rare_mod"] == 0 and x != 0:
                # Rare exception boundary: jump and reset counter.
                x = max(0, x - p["rare_drop"])
                count = 0
            return (x, y, count), True
        if a == p["reset_label"]:
            if x == 0 and y == 0:
                return s, False
            return (0, 0, 0), True
        if a == p["dec_label"]:
            if x <= 0:
                return s, False
            return (x - 1, y, count), True
        return s, False

    def _reward_rare_exception(self, s):
        return float(s[0])

    def _inv_rare_exception(self, s):
        return (s[0] >= 0 and s[1] >= 0,)

    def _step_delayed_visible(self, s, a):
        pending, value, mode = s
        p = self.params
        a = self._canon(a)
        if a == "start":
            if pending > 0:
                return s, False
            return (p["delay"], value, mode), True
        if a == "tick":
            if pending > 0:
                pending -= 1
                if pending == 0:
                    value = min(p["cap"], value + p["amount"])
            return (pending, value, mode), True
        if a == "cancel":
            if pending == 0:
                return s, False
            return (0, value, mode), True
        if a == "toggle":
            mode = 1 - mode
            return (pending, value, mode), True
        if a == "reset":
            if pending == 0 and value == 0:
                return s, False
            return (0, 0, mode), True
        return s, False

    def _reward_delayed_visible(self, s):
        return float(s[1])

    def _inv_delayed_visible(self, s):
        return (s[0] >= 0 and s[1] >= 0,)

    def _step_reversible_lock(self, s, a):
        x, locked, flag = s
        p = self.params
        a = self._canon(a)
        if a == "inc":
            if locked:
                return s, False
            x = min(p["cap"], x + 1); flag = 1 - flag
        elif a == "lock":
            if locked:
                return s, False
            locked = 1
        elif a == "unlock":
            if not locked:
                return s, False
            locked = 0
        elif a == "force_dec":
            if x <= 0:
                return s, False
            x -= 1
        elif a == "toggle_flag":
            flag = 1 - flag
        else:
            return s, False
        return (x, locked, flag), True

    def _reward_reversible_lock(self, s):
        return float(s[0])

    def _inv_reversible_lock(self, s):
        return (s[0] >= 0,)

    def _step_stochastic_coin(self, s, a):
        x, last = s
        p = self.params
        if a != p["flip_label"]:
            return s, False
        # Deterministic pseudo-random stream based on internal attempt counter; hidden
        # from observation as a stochastic transition family (same visible state/action
        # has different outcomes on successive calls).
        n = self.params.setdefault("_draws", 0)
        self.params["_draws"] = n + 1
        val = (self.seed + n * 1103515245 + 12345) & 0x7FFFFFFF
        if val % 2 == 0:
            x = min(p["cap"], x + 1); last = 1
        else:
            x = max(0, x - 1); last = 0
        return (x, last), True

    def _reward_stochastic_coin(self, s):
        return float(s[0])

    def _inv_stochastic_coin(self, s):
        return (s[0] >= 0,)

    # ----------------------------------------------------------- hidden / latent
    def observe(self, full):
        if self.kind in self.params.get("hidden_observe", {}):
            n = self.params["hidden_observe"][self.kind]
            return tuple(full[:n])
        return tuple(full)

    def _step_hidden_gate(self, s, a):
        # full state = [visible_count, visible_flag, hidden_phase, hidden_resource]
        count, flag, phase, hres = s
        p = self.params
        if a == p["probe_label"]:
            if phase % 2 == 0 and hres > 0:
                count = min(p["cap"], count + 1)
                hres -= 1
                phase = (phase + 1) % 4
                flag = 1 - flag
            else:
                phase = (phase + 1) % 4
        elif a == p["reset_label"]:
            phase = 0; hres = p["hres_max"]; flag = 0; count = 0
        elif a == p["toggle_label"]:
            flag = 1 - flag; phase = (phase + 2) % 4
        else:
            return s, False
        return (count, flag, phase, hres), True

    def _reward_hidden_gate(self, s):
        return float(s[0])

    def _inv_hidden_gate(self, s):
        return (s[0] >= 0,)

    def _step_hidden_resource(self, s, a):
        visible, hidden_res, hidden_mode = s
        p = self.params
        if a == p["use_label"]:
            if hidden_res > 0 and hidden_mode == 0:
                hidden_res -= 1; visible = min(p["cap"], visible + 1)
            else:
                hidden_mode = (hidden_mode + 1) % 3
        elif a == p["refill_label"]:
            hidden_res = min(p["res_cap"], hidden_res + 1)
            hidden_mode = (hidden_mode + 1) % 3
        elif a == p["reset_label"]:
            visible = 0; hidden_res = p["res_cap"]; hidden_mode = 0
        else:
            return s, False
        return (visible, hidden_res, hidden_mode), True

    def _reward_hidden_resource(self, s):
        return float(s[0])

    def _inv_hidden_resource(self, s):
        return (s[0] >= 0,)

    def _step_hidden_counter_effect(self, s, a):
        visible, hidden_counter = s
        p = self.params
        if a == p["inc_label"]:
            hidden_counter += 1
            amount = p["bonus"] if hidden_counter % p["every"] == 0 else 1
            visible = min(p["cap"], visible + amount)
        elif a == p["reset_label"]:
            visible = 0; hidden_counter = 0
        elif a == p["dec_label"]:
            if visible <= 0:
                return s, False
            visible -= 1
        else:
            return s, False
        return (visible, hidden_counter), True

    def _reward_hidden_counter_effect(self, s):
        return float(s[0])

    def _inv_hidden_counter_effect(self, s):
        return (s[0] >= 0,)

    def _step_hidden_mode(self, s, a):
        visible, hidden_mode = s
        p = self.params
        if a == p["a_label"]:
            if hidden_mode:
                visible = min(p["cap"], visible + 2)
            else:
                visible = max(0, visible - 1)
        elif a == p["b_label"]:
            hidden_mode = 1 - hidden_mode
        elif a == p["reset_label"]:
            visible = 0; hidden_mode = 0
        else:
            return s, False
        return (visible, hidden_mode), True

    def _reward_hidden_mode(self, s):
        return float(s[0])

    def _inv_hidden_mode(self, s):
        return (s[0] >= 0,)

    def _step_hidden_delay(self, s, a):
        visible, hidden_timer = s
        p = self.params
        if a == p["start_label"]:
            if hidden_timer == 0:
                hidden_timer = p["delay"]
            visible = visible  # pending completion hidden
        elif a == p["tick_label"]:
            if hidden_timer > 0:
                hidden_timer -= 1
                if hidden_timer == 0:
                    visible = min(p["cap"], visible + p["amount"])
        elif a == p["reset_label"]:
            visible = 0; hidden_timer = 0
        else:
            return s, False
        return (visible, hidden_timer), True

    def _reward_hidden_delay(self, s):
        return float(s[0])

    def _inv_hidden_delay(self, s):
        return (s[0] >= 0,)

    # ----------------------------------------------------------- dynamic changes
    def _step_version_threshold(self, s, a):
        value, progress, mode = s
        p = self.params
        if a == p["advance_label"]:
            progress = progress + 1
            mode = int(progress >= p["flip_at"])
        elif a == p["set_high"]:
            # Polarity flips after the observable progress threshold.
            value = 0 if mode else 1
        elif a == p["set_low"]:
            value = 1 if mode else 0
        elif a == p["bump"]:
            value = min(p["cap"], value + (2 if mode else 1))
        else:
            return s, False
        return (value, progress, mode), True

    def _reward_version_threshold(self, s):
        return float(s[0])

    def _inv_version_threshold(self, s):
        return (s[0] >= 0,)

    def _step_step_change_hidden(self, s, a):
        value, progress = s
        p = self.params
        self.params["_step_n"] = self.params.get("_step_n", 0) + 1
        changed = self.params["_step_n"] >= p["change_at"]
        if a == p["inc_label"]:
            if changed:
                value = max(0, value - 1) if p["flip"] else min(p["cap"], value + 2)
            else:
                value = min(p["cap"], value + 1)
        elif a == p["toggle_label"]:
            progress = 1 - progress
        elif a == p["reset_label"]:
            if value == 0:
                return s, False
            value = 0
        else:
            return s, False
        return (value, progress), True

    def _reward_step_change_hidden(self, s):
        return float(s[0])

    def _inv_step_change_hidden(self, s):
        return (s[0] >= 0,)

    def _step_trigger_rebind(self, s, a):
        value, mode, count = s
        p = self.params
        if a == p["rebind_label"]:
            mode = 1 - mode
            return (value, mode, count), True
        if a == p["act_a"]:
            if mode == 0:
                value = min(p["cap"], value + 1)
            else:
                value = max(0, value - 1)
            count += 1
        elif a == p["act_b"]:
            if mode == 0:
                value = max(0, value - 1)
            else:
                value = min(p["cap"], value + 2)
            count += 1
        elif a == p["reset_label"]:
            if value == 0 and mode == 0:
                return s, False
            value = 0; mode = 0
        else:
            return s, False
        return (value, mode, count), True

    def _reward_trigger_rebind(self, s):
        return float(s[0])

    def _inv_trigger_rebind(self, s):
        return (s[0] >= 0,)

    # ----------------------------------------------------------- real software
    def _step_sqlite_unique(self, s, a):
        # s = (exists0,qty0,exists1,qty1,exists2,qty2,count)
        p = self.params
        items = s[:6]; count = s[6]
        exists = list(items[0::2]); qty = list(items[1::2])
        db = sqlite3.connect(":memory:")
        try:
            db.execute("create table items(id integer primary key, qty integer unique, customer_active integer)")
            db.execute("create table ops(id integer primary key, total integer)")
            db.execute("insert into ops values(1,0)")
            for i in range(3):
                if exists[i]:
                    try:
                        db.execute("insert into items(id,qty,customer_active) values(?,?,?)", (i + 1, qty[i], 1))
                    except sqlite3.IntegrityError:
                        # reconstruct initial state with duplicate qty only if impossible; use distinct fallback
                        pass
            db.commit()
            before_count = db.execute("select total from ops where id=1").fetchone()[0]
            op = a
            if op.startswith("add:"):
                idx = int(op.split(":")[1]); q = int(op.split(":")[2])
                if idx < 0 or idx >= 3:
                    return s, False
                try:
                    db.execute("insert into items(id,qty,customer_active) values(?,?,1)", (idx + 1, q))
                    db.execute("update ops set total=total+1 where id=1")
                    db.commit()
                except sqlite3.IntegrityError:
                    db.rollback(); return s, False
            elif op.startswith("set:"):
                idx = int(op.split(":")[1]); q = int(op.split(":")[2])
                cur = db.execute("select 1 from items where id=?", (idx + 1,)).fetchone()
                if not cur:
                    return s, False
                try:
                    db.execute("update items set qty=? where id=?", (q, idx + 1))
                    db.commit()
                except sqlite3.IntegrityError:
                    db.rollback(); return s, False
            elif op.startswith("remove:"):
                idx = int(op.split(":")[1])
                cur = db.execute("select 1 from items where id=?", (idx + 1,)).fetchone()
                if not cur:
                    return s, False
                db.execute("delete from items where id=?", (idx + 1,))
                db.execute("update ops set total=total+1 where id=1")
                db.commit()
            elif op == p["flip_user_label"]:
                pass
            else:
                return s, False
            rows = {r[0]: r[1] for r in db.execute("select id,qty from items")}
            new_ex = [1 if (i + 1) in rows else 0 for i in range(3)]
            new_qty = [rows.get(i + 1, 0) for i in range(3)]
            count = db.execute("select total from ops where id=1").fetchone()[0]
            out = []
            for i in range(3):
                out.extend([new_ex[i], new_qty[i]])
            return tuple(out) + (count,), True
        finally:
            db.close()

    def _reward_sqlite_unique(self, s):
        return float(s[6])

    def _inv_sqlite_unique(self, s):
        return (s[6] >= 0,)

    def _step_sqlite_trigger(self, s, a):
        # state: (row1_active, row1_amount, row2_active, row2_amount, log_count, customer_active)
        r1, a1, r2, a2, logc, user = s
        p = self.params
        db = sqlite3.connect(":memory:")
        try:
            db.execute("create table accounts(id integer primary key, active integer, amount integer)")
            db.execute("create table audit(id integer primary key autoincrement, msg text)")
            db.execute("create trigger trg_after_insert after insert on accounts begin insert into audit(msg) values('ins'); end")
            db.execute("create trigger trg_after_delete after delete on accounts begin insert into audit(msg) values('del'); end")
            if r1:
                db.execute("insert into accounts(id,active,amount) values(1,1,?)", (a1,))
            if r2:
                db.execute("insert into accounts(id,active,amount) values(2,1,?)", (a2,))
            before_audit = db.execute("select count(*) from audit").fetchone()[0]
            op = a
            if op.startswith("add:"):
                idx = int(op.split(":")[1]); amt = int(op.split(":")[2])
                if not user:
                    return s, False
                try:
                    db.execute("insert into accounts(id,active,amount) values(?,1,?)", (idx, amt))
                    db.commit()
                except sqlite3.IntegrityError:
                    db.rollback(); return s, False
            elif op.startswith("del:"):
                idx = int(op.split(":")[1])
                cur = db.execute("select 1 from accounts where id=?", (idx,)).fetchone()
                if not cur:
                    return s, False
                db.execute("delete from accounts where id=?", (idx,))
                db.commit()
            elif op == p["toggle_user_label"]:
                user = 1 - user
            else:
                return s, False
            rows = {r[0]: r[1] for r in db.execute("select id,active from accounts")}
            vals = {r[0]: r[2] for r in db.execute("select id,active,amount from accounts")}
            logc = db.execute("select count(*) from audit").fetchone()[0] + (s[4] - before_audit if s[4] >= before_audit else 0)
            return (int(1 in rows), vals.get(1, 0), int(2 in rows), vals.get(2, 0), before_audit, user), True
        finally:
            db.close()

    def _reward_sqlite_trigger(self, s):
        return float(s[1] + s[3])

    def _inv_sqlite_trigger(self, s):
        return (s[4] >= 0,)

    def _step_sqlite_workflow(self, s, a):
        # state: (queued, done, failed, max_cap)
        queued, done, failed, cap = s
        p = self.params
        db = sqlite3.connect(":memory:")
        try:
            db.execute("create table jobs(id integer primary key, state text)")
            db.execute("create table stats(id integer primary key, done integer default 0)")
            db.execute("insert into stats(id,done) values(1,0)")
            for i in range(queued):
                db.execute("insert into jobs(id,state) values(?, 'queued')", (i + 1,))
            for i in range(done):
                db.execute("insert into jobs(id,state) values(?, 'done')", (queued + i + 1,))
            op = a
            if op.startswith("enqueue:"):
                n = int(op.split(":")[1])
                total = db.execute("select count(*) from jobs").fetchone()[0]
                if total + n > cap:
                    return s, False
                for _ in range(n):
                    total += 1
                    db.execute("insert into jobs(id,state) values(?, 'queued')", (total,))
                db.commit()
            elif op == p["work_label"]:
                cur = db.execute("select id from jobs where state='queued' order by id limit 1").fetchone()
                if not cur:
                    return s, False
                db.execute("update jobs set state='done' where id=?", (cur[0],))
                db.commit()
            elif op == p["retry_label"]:
                cur = db.execute("select id from jobs where state='queued' order by id desc limit 1").fetchone()
                if not cur:
                    return s, False
                db.execute("update jobs set state='queued' where id=?", (cur[0],))
                db.commit()
            elif op == p["fail_label"]:
                cur = db.execute("select id from jobs where state='queued' order by id limit 1").fetchone()
                if not cur:
                    return s, False
                db.execute("update jobs set state='failed' where id=?", (cur[0],))
                db.commit()
            else:
                return s, False
            queued = db.execute("select count(*) from jobs where state='queued'").fetchone()[0]
            done = db.execute("select count(*) from jobs where state='done'").fetchone()[0]
            failed = db.execute("select count(*) from jobs where state='failed'").fetchone()[0]
            return (queued, done, failed, cap), True
        finally:
            db.close()

    def _reward_sqlite_workflow(self, s):
        return float(s[1])

    def _inv_sqlite_workflow(self, s):
        return (s[0] >= 0 and s[3] >= 0,)

    def _fs_sync(self, root: Path, state: Tuple[Any, ...]):
        # state: (exists0,size0,ro0, exists1,size1,ro1, total_size, link_active)
        n = 2
        for i in range(n):
            ex, size, ro = state[i * 3], state[i * 3 + 1], state[i * 3 + 2]
            p = root / f"f{i}"
            if p.exists() or p.is_symlink():
                try:
                    p.chmod(0o644)
                except Exception:
                    pass
                p.unlink()
            if ex:
                p.write_bytes(b"x" * max(0, int(size)))
                if ro:
                    p.chmod(0o444)
        lp = root / "current"
        if lp.is_symlink():
            lp.unlink()
        if state[-1]:
            lp.symlink_to("f0")

    def _fs_observe(self, root: Path, old_state: Tuple[Any, ...]) -> Tuple[Any, ...]:
        vals = []
        total = 0
        for i in range(2):
            p = root / f"f{i}"
            if p.exists():
                st = p.stat()
                size = st.st_size
                ro = int(not (st.st_mode & stat.S_IWUSR))
                vals.extend([1, size, ro])
                total += size
            else:
                vals.extend([0, 0, 0])
        link = int((root / "current").is_symlink())
        return tuple(vals) + (total, link)

    def _step_filesystem_real(self, s, a):
        root = Path(self.params["root"])
        root.mkdir(parents=True, exist_ok=True)
        # Clean any stray entries then rebuild actual filesystem from state.
        for child in list(root.iterdir()):
            try:
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.chmod(0o644) if child.exists() and not child.is_symlink() else None
                    child.unlink()
            except Exception:
                try:
                    child.unlink()
                except Exception:
                    pass
        self._fs_sync(root, s)
        op = a
        try:
            if op.startswith("rw:"):
                idx = int(op.split(":")[1]); n = int(op.split(":")[2])
                p = root / f"f{idx}"
                if p.exists():
                    if not (p.stat().st_mode & stat.S_IWUSR):
                        return s, False
                    with p.open("ab") as f:
                        f.write(b"x" * n)
                else:
                    p.write_bytes(b"x" * n)
            elif op.startswith("ro:"):
                idx = int(op.split(":")[1]); p = root / f"f{idx}"
                if not p.exists():
                    return s, False
                p.chmod(0o444)
            elif op.startswith("unlink:"):
                idx = int(op.split(":")[1]); p = root / f"f{idx}"
                if not p.exists():
                    return s, False
                p.unlink()
            elif op == self.params["link_label"]:
                (root / "current").symlink_to("f0")
            elif op == self.params["unlink_link_label"]:
                if not (root / "current").is_symlink():
                    return s, False
                (root / "current").unlink()
            else:
                return s, False
        except OSError:
            return s, False
        return self._fs_observe(root, s), True

    def _reward_filesystem_real(self, s):
        return float(s[-2])

    def _inv_filesystem_real(self, s):
        return (s[-2] >= 0,)

    def _git_run(self, repo: Path, args: List[str]) -> int:
        env = {
            "PATH": "/usr/bin:/bin",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
        }
        p = subprocess.run(
            ["/usr/bin/git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=V2", "-c", "user.email=v2@example.invalid", *args],
            cwd=repo, env=env, capture_output=True, timeout=5,
        )
        return p.returncode

    def _step_git_real(self, s, a):
        # state: (on_main, has_topic, dirty, commits_main, commits_topic, staged_count)
        root = Path(self.params["root"])
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True, exist_ok=True)
        self._git_run(root, ["init", "-q"])
        (root / "base.txt").write_text("base\n")
        self._git_run(root, ["add", "base.txt"])
        self._git_run(root, ["commit", "-qm", "base"])
        on_main, has_topic, dirty, cm, ct, staged = s
        if has_topic:
            self._git_run(root, ["branch", "topic"])
            self._git_run(root, ["checkout", "-q", "topic"])
            for _ in range(ct):
                (root / "topic.txt").write_text(f"t{_}\n")
                self._git_run(root, ["add", "topic.txt"])
                self._git_run(root, ["commit", "-qm", "topic"])
        self._git_run(root, ["checkout", "-q", "main" if on_main else "topic"])
        for _ in range(cm):
            (root / "main.txt").write_text(f"m{_}\n")
            self._git_run(root, ["add", "main.txt"])
            self._git_run(root, ["commit", "-qm", "main"])
        if dirty:
            (root / "dirty.txt").write_text("dirty\n")
        op = a
        if op == "edit":
            (root / "dirty.txt").write_text("changed\n")
            dirty = 1
        elif op == "commit":
            if not dirty and staged == 0:
                return s, False
            self._git_run(root, ["add", "-A"])
            if self._git_run(root, ["commit", "-qm", "work"]) != 0:
                return s, False
            dirty = 0
            if on_main:
                cm += 1
            else:
                ct += 1
        elif op == "create_topic":
            if has_topic:
                return s, False
            has_topic = 1
            self._git_run(root, ["branch", "topic"])
        elif op == "checkout_topic":
            if not has_topic or dirty:
                return s, False
            if self._git_run(root, ["checkout", "-q", "topic"]) != 0:
                return s, False
            on_main = 0
        elif op == "checkout_main":
            if dirty:
                return s, False
            if self._git_run(root, ["checkout", "-q", "main"]) != 0:
                return s, False
            on_main = 1
        elif op == "discard":
            if not dirty:
                return s, False
            dirty = 0
        else:
            return s, False
        status = subprocess.run(["/usr/bin/git", "ls-files", "--error-unmatch", "dirty.txt"], cwd=root, capture_output=True).returncode == 0
        staged = int(status)
        return (int(on_main), int(has_topic), int(dirty), cm, ct, staged), True

    def _reward_git_real(self, s):
        return float(s[3] + s[4])

    def _inv_git_real(self, s):
        return (s[3] >= 0 and s[4] >= 0,)


def _make_spec(idx: int, category: str, kind: str, seed: int, params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": f"v2-{category[:4]}-{idx:03d}",
        "category": category,
        "kind": kind,
        "seed": seed,
        "params": params,
    }


def build_manifest(seed: int = BENCH_SEED) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    specs: List[Dict[str, Any]] = []
    idx = 0

    def add(category, kind, params):
        nonlocal idx
        specs.append(_make_spec(idx, category, kind, rng.randrange(1, 2**31 - 1), params))
        idx += 1

    # 1. familiar_structure (20)
    for j in range(5):
        n = 2 + (j % 3)
        deps = [[i - 1] if i > 0 else [] for i in range(n)]
        if n >= 3 and j % 2:
            deps[1] = [0]; deps[2] = [0, 1]
        bits = [0] * n
        bits[0] = 1
        labels = [f"{_tok(rng,'e')}_{i}" for i in range(n)]
        add("familiar_structure", "dep_chain", {
            "n": n, "deps": deps, "initial_full": bits + [sum(bits)],
            "labels": labels, "label_index": {l: i for i, l in enumerate(labels)},
            "randomized": True,
        })
        cap = rng.randint(4, 8)
        rename = {k: _tok(rng, "c") for k in ["inc_x", "dec_x", "inc_y", "dec_y", "swap", "reset_x"]}
        add("familiar_structure", "counter_ops", {
            "cap_x": cap, "cap_y": cap, "rename": rename,
            "initial_full": [rng.randint(0, min(2, cap)), rng.randint(0, min(2, cap)), 0, 0],
            "labels": list(rename.values()), "randomized": True,
        })
        rename2 = {k: _tok(rng, "r") for k in ["collect", "spend", "enable", "disable", "reserve", "release"]}
        cap2 = rng.randint(3, 7)
        add("familiar_structure", "resource_gate", {
            "cap": cap2, "spare_cap": 2, "rename": rename2,
            "initial_full": [rng.randint(0, 1), 0, 0, 0],
            "labels": list(rename2.values()), "randomized": True,
        })
        add("familiar_structure", "entity_permissions", {
            "n": 3, "cap": rng.randint(3, 8),
            "initial_full": [rng.randint(0, 1), 0, 0, 0, 0, 0, 0, 0, 0, 0],
            "labels": [f"{op}:{i}:{v}" for op in ("write", "chmod_ro", "chmod_rw", "delete") for i in range(3) for v in ((1, 2) if op == "write" else (0,))],
            "randomized": True,
        })

    # 2. unfamiliar_composition (20)
    for j in range(4):
        cap = rng.randint(4, 8)
        rename = {k: _tok(rng, "cc") for k in ["inc_x", "inc_y", "refill", "transfer", "toggle_active", "drain_x"]}
        add("unfamiliar_composition", "coupled_counters", {
            "cap": cap, "res_cap": rng.randint(3, 6), "rename": rename,
            "initial_full": [rng.randint(0, 2), rng.randint(0, 1), rng.randint(1, 3), 0, 0],
            "labels": list(rename.values()), "randomized": True,
        })
        rename2 = {k: _tok(rng, "mr") for k in ["toggle_mode", "act_a", "act_b", "reset"]}
        add("unfamiliar_composition", "mode_routes", {
            "cap": rng.randint(4, 10), "rename": rename2,
            "initial_full": [0, rng.randint(0, 2), rng.randint(0, 1), 0],
            "labels": list(rename2.values()), "randomized": True,
        })
        n = 3 + (j % 2)
        deps = [[i - 1] if i > 0 else [] for i in range(n)]
        labels = [f"{_tok(rng,'cg')}_{i}" for i in range(n)]
        add("unfamiliar_composition", "cascade_gate", {
            "n": n, "deps": deps, "res_cap": rng.randint(3, 6),
            "label_index": {l: i for i, l in enumerate(labels)},
            "refill_label": _tok(rng, "refill"), "reset_label": _tok(rng, "reset"),
            "initial_full": [0] * n + [rng.randint(1, 3), 0],
            "labels": labels + [_tok(rng, "refill"), _tok(rng, "reset")],
        })
        # fix labels to match refill/reset keys
        specs[-1]["params"]["labels"] = labels + [specs[-1]["params"]["refill_label"], specs[-1]["params"]["reset_label"]]
        rename3 = {k: _tok(rng, "ta") for k in ["pump", "drain", "vent", "raise_threshold", "lower_threshold"]}
        add("unfamiliar_composition", "threshold_alarm", {
            "cap": rng.randint(4, 8), "p_cap": 6, "max_threshold": 5,
            "rename": rename3,
            "initial_full": [rng.randint(0, 2), rng.randint(0, 2), 0, rng.randint(2, 4)],
            "labels": list(rename3.values()), "randomized": True,
        })
        rename4 = {k: _tok(rng, "wf") for k in ["start", "configure", "validate", "fail", "repair", "restart"]}
        add("unfamiliar_composition", "two_stage_workflow", {
            "rename": rename4, "initial_full": [0, 0, 0, 0, 0, 0],
            "labels": list(rename4.values()), "randomized": True,
        })

    # 3. unseen_mechanisms (30): 5 each of 6 kinds
    for j in range(5):
        mod = rng.choice([7, 9, 11, 13])
        mod2 = rng.choice([5, 7])
        add("unseen_mechanisms", "mod_advance", {
            "mod": mod, "mod2": mod2,
            "adv_prefix": _tok(rng, "adv"),
            "reset_label": _tok(rng, "rst"), "swap_label": _tok(rng, "swap"),
            "initial_full": [rng.randrange(mod), rng.randrange(mod2)],
            "labels": [f"{params_adv}_{k}" for params_adv in [_tok(rng, "adv")] for k in (2, 3, 5)] if False else [],
        })
        # correct labels using actual adv_prefix
        p = specs[-1]["params"]
        p["labels"] = [f"{p['adv_prefix']}_{k}" for k in (2, 3, 5)] + [p["reset_label"], p["swap_label"]]
        cap = rng.randint(8, 20); capy = rng.randint(8, 20)
        rename = {k: _tok(rng, "sq") for k in ["square", "double", "inc", "y_bump", "toggle", "reset"]}
        add("unseen_mechanisms", "square_nonlinear", {
            "cap": cap, "cap_y": capy, "rename": rename,
            "initial_full": [rng.randint(0, 3), rng.randint(0, 3), 0],
            "labels": list(rename.values()), "randomized": True,
        })
        add("unseen_mechanisms", "rare_exception", {
            "cap": rng.randint(4, 8), "rare_mod": rng.choice([3, 4, 5]), "rare_drop": rng.randint(1, 3),
            "inc_label": _tok(rng, "inc"), "dec_label": _tok(rng, "dec"), "reset_label": _tok(rng, "rst"),
            "initial_full": [0, 0, 0],
        })
        p = specs[-1]["params"]; p["labels"] = [p["inc_label"], p["dec_label"], p["reset_label"]]
        rename2 = {k: _tok(rng, "dl") for k in ["start", "tick", "cancel", "toggle", "reset"]}
        add("unseen_mechanisms", "delayed_visible", {
            "delay": rng.randint(2, 4), "amount": rng.randint(1, 3), "cap": rng.randint(5, 10),
            "rename": rename2, "initial_full": [0, rng.randint(0, 1), 0],
            "labels": list(rename2.values()),
        })
        rename3 = {k: _tok(rng, "rl") for k in ["inc", "lock", "unlock", "force_dec", "toggle_flag"]}
        add("unseen_mechanisms", "reversible_lock", {
            "cap": rng.randint(4, 9), "rename": rename3,
            "initial_full": [rng.randint(0, 2), 0, 0],
            "labels": list(rename3.values()),
        })
        add("unseen_mechanisms", "stochastic_coin", {
            "flip_label": _tok(rng, "flip"), "cap": rng.randint(4, 8),
            "initial_full": [rng.randint(1, 3), 0],
            "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["flip_label"]]; p["_draws"] = 0

    # 4. hidden_latent (20): 5 kinds with 4 seeds each
    for j in range(4):
        cap = rng.randint(4, 8)
        add("hidden_latent", "hidden_gate", {
            "cap": cap, "hres_max": 2,
            "hidden_observe": {"hidden_gate": 2},
            "probe_label": _tok(rng, "probe"), "reset_label": _tok(rng, "reset"), "toggle_label": _tok(rng, "toggle"),
            "initial_full": [0, 0, 0, 2],
            "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["probe_label"], p["reset_label"], p["toggle_label"]]
        p["initial_full"] = (p["initial_full"],)  # placeholder replaced below
        # provide proper tuple list (hidden observe first two)
        p["initial_full"] = [0, 0, 0, 2]
        add("hidden_latent", "hidden_resource", {
            "cap": rng.randint(4, 8), "res_cap": rng.randint(2, 4),
            "hidden_observe": {"hidden_resource": 1},
            "use_label": _tok(rng, "use"), "refill_label": _tok(rng, "refill"), "reset_label": _tok(rng, "reset"),
            "initial_full": [0, rng.randint(1, 3), 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["use_label"], p["refill_label"], p["reset_label"]]
        add("hidden_latent", "hidden_counter_effect", {
            "cap": rng.randint(5, 10), "bonus": rng.randint(2, 3), "every": rng.choice([2, 3, 4]),
            "hidden_observe": {"hidden_counter_effect": 1},
            "inc_label": _tok(rng, "inc"), "dec_label": _tok(rng, "dec"), "reset_label": _tok(rng, "reset"),
            "initial_full": [0, 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["inc_label"], p["dec_label"], p["reset_label"]]
        add("hidden_latent", "hidden_mode", {
            "cap": rng.randint(4, 9), "hidden_observe": {"hidden_mode": 1},
            "a_label": _tok(rng, "a"), "b_label": _tok(rng, "b"), "reset_label": _tok(rng, "reset"),
            "initial_full": [0, rng.randint(0, 1)], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["a_label"], p["b_label"], p["reset_label"]]
        add("hidden_latent", "hidden_delay", {
            "cap": rng.randint(4, 8), "delay": rng.randint(2, 4), "amount": rng.randint(1, 3),
            "hidden_observe": {"hidden_delay": 1},
            "start_label": _tok(rng, "start"), "tick_label": _tok(rng, "tick"), "reset_label": _tok(rng, "reset"),
            "initial_full": [0, 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["start_label"], p["tick_label"], p["reset_label"]]

    # 5. dynamic_change (15): 5 each of 3 kinds
    for j in range(5):
        add("dynamic_change", "version_threshold", {
            "flip_at": rng.randint(2, 4), "cap": rng.randint(4, 8),
            "advance_label": _tok(rng, "adv"), "set_high": _tok(rng, "hi"),
            "set_low": _tok(rng, "lo"), "bump": _tok(rng, "bump"),
            "initial_full": [0, 0, 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["advance_label"], p["set_high"], p["set_low"], p["bump"]]
        add("dynamic_change", "step_change_hidden", {
            "change_at": rng.randint(4, 8), "cap": rng.randint(5, 10), "flip": bool(j % 2),
            "inc_label": _tok(rng, "inc"), "toggle_label": _tok(rng, "tog"), "reset_label": _tok(rng, "rst"),
            "initial_full": [0, 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["inc_label"], p["toggle_label"], p["reset_label"]]; p["_step_n"] = 0
        add("dynamic_change", "trigger_rebind", {
            "cap": rng.randint(5, 10),
            "rebind_label": _tok(rng, "reb"), "act_a": _tok(rng, "xa"), "act_b": _tok(rng, "xb"), "reset_label": _tok(rng, "rst"),
            "initial_full": [0, 0, 0], "labels": [],
        })
        p = specs[-1]["params"]; p["labels"] = [p["rebind_label"], p["act_a"], p["act_b"], p["reset_label"]]

    # 6. real_software (15): 5 sqlite_unique, 3 sqlite_trigger, 2 sqlite_workflow, 3 filesystem_real, 2 git_real
    for j in range(5):
        labels = [f"add:{i}:{q}" for i in range(3) for q in range(1, 4)] + [f"set:{i}:{q}" for i in range(3) for q in (1, 2)] + [f"remove:{i}" for i in range(3)] + ["flip_user"]
        add("real_software", "sqlite_unique", {
            "flip_user_label": "flip_user",
            "initial_full": [1, 1, 0, 0, 0, 0, 0],
            "labels": labels,
        })
    for j in range(3):
        labels = [f"add:1:{j+1}", f"add:2:{j+2}", "del:1", "del:2", f"toggle_user"]
        add("real_software", "sqlite_trigger", {
            "toggle_user_label": "toggle_user",
            "initial_full": [rng.randint(0, 1), rng.randint(1, 3), 0, 0, 0, 1],
            "labels": labels,
        })
    for j in range(2):
        add("real_software", "sqlite_workflow", {
            "work_label": "work", "retry_label": "retry", "fail_label": "fail",
            "initial_full": [rng.randint(0, 1), rng.randint(0, 1), 0, 4],
            "labels": ["enqueue:1", "enqueue:2", "work", "retry", "fail"],
        })
    fs_base = Path(tempfile.gettempdir()) / "sdv2_bench"
    fs_base.mkdir(parents=True, exist_ok=True)
    for j in range(3):
        root = str(fs_base / f"fs_{j}")
        Path(root).mkdir(parents=True, exist_ok=True)
        add("real_software", "filesystem_real", {
            "root": root, "link_label": "link", "unlink_link_label": "unlink_link",
            "initial_full": [0, 0, 0, 0, 0, 0, 0, 0],
            "labels": [f"rw:0:{q}" for q in (1, 2)] + [f"rw:1:{q}" for q in (1, 2)] + ["ro:0", "ro:1", "unlink:0", "unlink:1", "link", "unlink_link"],
        })
    for j in range(2):
        root = str(fs_base / f"git_{j}")
        Path(root).mkdir(parents=True, exist_ok=True)
        add("real_software", "git_real", {
            "root": root,
            "initial_full": [1, 0, 0, 0, 0, 0],
            "labels": ["edit", "commit", "create_topic", "checkout_topic", "checkout_main", "discard"],
        })

    if len(specs) != 120:
        raise AssertionError(f"expected 120 environments, got {len(specs)}")
    return specs


class BenchAdapter:
    """Generic interaction adapter exposing only observations/actions/execute/reset/snapshot.

    For white-box mode, source/metadata are available through inspect(), but Phase 17
    discovery is not given extracted behavioral rules. Snapshot/restore includes hidden
    full state so hidden-state environments are fairly Markov in the full state but
    partially observed by the learner.
    """

    def __init__(self, world: V2World, mode: str = "black-box"):
        self.world = world
        self.mode = mode
        self.counters = PhaseCounters()
        self._full = world.initial_full()
        self._state = world.observe(self._full)
        self.log: List[Dict[str, Any]] = []
        self.sequence = 0

    def capabilities(self) -> Dict[str, bool]:
        self.counters.metadata_queries += 1
        return {"inspect": True, "observe": True, "execute": True, "reset": True, "snapshot": True, "restore": True}

    def inspect(self) -> Dict[str, Any]:
        self.counters.inspections += 1
        out = {"mode": self.mode, "actions": self.available_actions(), "capabilities": self.capabilities()}
        if self.mode == "grey-box":
            out["metadata"] = self.world.metadata()
        elif self.mode == "white-box":
            out["metadata"] = self.world.metadata()
            out["source"] = self.world.source_text()
        return out

    def reset(self):
        self.counters.resets += 1
        # reset hidden/dynamic internal counters deterministically from spec seed
        self.world.params.pop("_draws", None)
        self.world.params["_step_n"] = 0
        self._full = self.world.initial_full()
        self._state = self.world.observe(self._full)
        return self.observe()

    def observe(self):
        self.counters.observations += 1
        self._state = tuple(self.world.observe(self._full))
        return self._state

    def available_actions(self):
        self.counters.metadata_queries += 1
        return list(self.world.labels())

    def execute(self, action: str) -> Outcome:
        self.counters.actions += 1
        self.sequence += 1
        before = self._full
        ns, ok = self.world.step(before, action)
        if ok:
            self._full = tuple(ns)
        self._state = tuple(self.world.observe(self._full))
        out = Outcome(
            state=self._state,
            accepted=bool(ok),
            reward=self.world.reward(self._full),
            terminated=self.world.terminated(self._full),
            invariants=self.world.invariants(self._full),
        )
        self.log.append({"seq": self.sequence, "action": action, "before": list(self._state), "after": list(out.state), "accepted": out.accepted})
        return out

    def snapshot(self):
        self.counters.snapshots += 1
        return copy.deepcopy(self._full)

    def restore(self, snap):
        self.counters.restores += 1
        self._full = copy.deepcopy(snap)
        self._state = tuple(self.world.observe(self._full))

    def state(self):
        return tuple(self.world.observe(self._full))

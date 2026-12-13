"""Bounded learner. Has no evaluator, answer or environment implementation imports."""

import json
import math
import random
import sqlite3
import time
from collections import Counter, defaultdict

from language import apply, bank, describe, digest, parse, repair

UNKNOWN = "UNKNOWN"


class Budget:
    def __init__(self, allowed, maximum=250, seconds=90, cents=0, tokens=0, forbidden=()):
        if (
            not 0 <= maximum <= 250
            or not 0 <= seconds <= 300
            or not 0 <= cents <= 1000
            or not 0 <= tokens <= 120000
        ):
            raise ValueError("budget")
        self.allowed = set(allowed) - set(forbidden)
        self.left = maximum
        self.cents = cents
        self.tokens = tokens
        self.deadline = time.monotonic() + seconds

    def charge(self, a, cents=0, tokens=0):
        if a not in self.allowed or self.left <= 0 or time.monotonic() >= self.deadline:
            raise PermissionError("action or time budget")
        if not 0 <= cents <= self.cents or not 0 <= tokens <= self.tokens:
            raise PermissionError("cost budget")
        self.cents -= cents
        self.tokens -= tokens
        self.left -= 1


def facts(s):
    _caps, actions = parse(s)
    return {
        "resources": s["fields"],
        "documented": s["documentation"],
        "actions": {
            a: {
                "parameters": s["actions"][a].get("args", {}),
                "declared": describe(s, r),
                "dependencies": [
                    list(s["fields"])[j]
                    for j in sorted(
                        {k for i, _, _ in r[0] for k in (i if isinstance(i, tuple) else (i,))}
                        | {
                            n - 100
                            for i, _, n in r[0] + r[1]
                            if not isinstance(i, tuple) and n >= 100
                        }
                    )
                ],
                "changes": [list(s["fields"])[i] for i, _, _ in r[1]],
            }
            for a, r in actions.items()
        },
        "unknown": ["unobserved inputs", "concurrent changes", "unlisted operations"],
    }


class Learner:
    def __init__(self, s, mode="F", prior=None):
        self.s = s
        self.mode = mode
        self.caps, self.docs = parse(s)
        self.rules = bank(s)
        self.live = {a: list(range(len(v))) for a, v in self.rules.items()}
        self.audit = []
        self.count = defaultdict(Counter)
        self.checked = Counter()
        self.confirmed = set()
        self.expanded = set()
        self.revision = Counter()
        self.tried = set()
        self.rng = random.Random(812)
        self.cache = {}
        self.scores = {}
        self.prior = {}
        for a, k in (prior or {}).items():
            if a not in self.live or type(k) != int or k not in self.live[a]:
                raise ValueError("proposal")
            self.prior[a] = k
            if mode in ("B", "F", "G"):
                self.live[a].remove(k)
                self.live[a].insert(0, k)

    def valid(self, x, a):
        return (
            a in self.live
            and len(x) == len(self.caps)
            and all(type(v) == int and 0 <= v <= c for v, c in zip(x, self.caps))
        )

    def votes(self, x, a):
        return Counter(apply(self.rules[a][i], x, self.caps) for i in self.live[a])

    def predict(self, x, a):
        if not self.valid(x, a):
            return UNKNOWN, "SPECULATIVE", "F3"
        key = (x, a)
        if key in self.cache:
            return self.cache[key], "VERIFIED", "F0"
        observed = self.count.get(key)
        if self.mode == "B":
            if a not in self.prior:
                return UNKNOWN, "SPECULATIVE", "F3"
            return apply(self.rules[a][self.prior[a]], x, self.caps), "INFERRED", "F1"
        if self.s.get("partial") or not self.live[a]:
            if not observed:
                return UNKNOWN, "SPECULATIVE" if self.live[a] else "CONTRADICTED", "F2"
            return (
                observed.most_common(1)[0][0],
                "CONTRADICTED" if len(observed) > 1 else "INFERRED",
                "F2",
            )
        if self.mode in ("C", "D"):
            if not observed:
                return UNKNOWN, "SPECULATIVE", "F3"
            return next(iter(observed)), "INFERRED", "F1"
        votes = self.votes(x, a)
        if len(votes) == 1 and self.checked[a] >= 2 and key in self.confirmed:
            y = next(iter(votes))
            if len(self.cache) >= 256:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = y
            return y, "VERIFIED", "F1"
        if self.mode == "E" or not self.audit:
            return apply(self.rules[a][self.live[a][0]], x, self.caps), "INFERRED", "F1"
        y, n = votes.most_common(1)[0]
        return (
            (y, "INFERRED", "F3") if n * 2 > sum(votes.values()) else (UNKNOWN, "SPECULATIVE", "F3")
        )

    def observe(self, x, a, y):
        if len(self.audit) >= 250:
            raise ValueError("observation limit")
        if not self.valid(x, a) or (y is not None and not self.valid(y, a)):
            raise ValueError("observation")
        before, status, _ = self.predict(x, a)
        key = (x, a)
        old = self.live[a]
        keep = [i for i in old if apply(self.rules[a][i], x, self.caps) == y]
        if old and not keep and a not in self.expanded and not self.s.get("partial"):
            self.expanded.add(a)
            evidence = [(r["x"], r["y"]) for r in self.audit if r["a"] == a] + [(x, y)]
            extra = repair(self.caps, self.docs[a][1], evidence)
            offset = len(self.rules[a])
            self.rules[a].extend(extra)
            keep = list(range(offset, offset + len(extra)))
        challenge = False
        if keep != old:
            self.live[a] = keep
            self.checked[a] = 0
            self.revision[a] += 1
            self.cache = {k: v for k, v in self.cache.items() if k[1] != a}
            self.confirmed = {k for k in self.confirmed if k[1] != a}
        elif old and not self.s.get("partial"):
            if key not in self.confirmed:
                self.checked[a] += 1
            self.confirmed.add(key)
            challenge = True
        self.count[key][y] += 1
        self.tried.add(key)
        wrong = before != UNKNOWN and before != y
        fields = (
            []
            if not wrong
            else ["permission"]
            if before is None or y is None
            else [k for k, v, w in zip(self.s["fields"], before, y) if v != w]
        )
        self.audit.append(
            {
                "x": x,
                "a": a,
                "y": y,
                "prediction": before,
                "status": status,
                "discrepancy": fields,
                "removed": len(set(old) - set(keep)),
                "remaining": len(keep),
                "revision": self.revision[a],
                "challenge": challenge,
            }
        )

    def next_query(self, pool, budget, weights=None):
        remaining = [
            (x, a)
            for x, a in pool
            if a in budget.allowed and ((x, a) not in self.tried or self.s.get("partial"))
        ]
        if not remaining or not budget.left:
            return None
        if self.mode in ("C", "E"):
            return self.rng.choice(remaining)

        def score(q):
            x, a = q
            n = self.revision[a]
            key = (q, n)
            if key not in self.scores:
                counts = self.votes(x, a)
                total = sum(counts.values())
                h = sum(c / total * math.log2(total / c) for c in counts.values())
                if len(self.scores) > 4096:
                    self.scores.clear()
                self.scores[key] = h
            h = self.scores[key]
            if self.s.get("partial"):
                h += 1 / (1 + sum(self.count.get(q, {}).values()))
            elif not self.live[a]:
                return 0
            elif self.checked[a] < 2:
                h += 0.01
            relevance, cost, risk = (weights or {}).get(a, (1, 1, 0))
            return h * relevance / (max(0.001, cost) * (1 + risk))

        best = max(remaining, key=score)
        return best if score(best) > 0 else None

    def distribution(self, x, a):
        # Beta(1,1) prior for success/failure. No fabricated transition on unseen inputs.
        hist = self.count.get((x, a), {})
        n = sum(hist.values())
        return {
            "n": n,
            "p_success": (n - hist.get(None, 0) + 1) / (n + 2),
            "ood": not self.valid(x, a),
            "contradictory": len(hist) > 1,
        }

    def snapshot(self):
        return {
            "schema": self.s,
            "prior": self.prior,
            "history": self.audit,
            "checked": dict(self.checked),
            "revisions": dict(self.revision),
            "live": self.live,
            "rules": {
                a: describe(self.s, self.rules[a][ids[0]]) if ids else UNKNOWN
                for a, ids in self.live.items()
            },
        }


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS versions (id INTEGER PRIMARY KEY, fingerprint TEXT, shape TEXT, data TEXT)"
        )

    def save(self, learner, calibration=None):
        s = learner.s
        data = learner.snapshot() | {"calibration": calibration}
        with self.db:
            return self.db.execute(
                "INSERT INTO versions(fingerprint,shape,data) VALUES (?,?,?)",
                (digest(s), digest([s["fields"], s["actions"]]), json.dumps(data)),
            ).lastrowid

    def restore(self, s, version=None):
        row = self.db.execute(
            "SELECT data FROM versions WHERE fingerprint=? AND (? IS NULL OR id=?) ORDER BY id DESC LIMIT 1",
            (digest(s), version, version),
        ).fetchone()
        if row:
            d = json.loads(row[0])
            obj = Learner(s, "G", d["prior"])
            for r in d["history"]:
                obj.observe(tuple(r["x"]), r["a"], None if r["y"] is None else tuple(r["y"]))
            return obj
        # A similar structure supplies hypotheses only. Never inherit evidence.
        row = self.db.execute(
            "SELECT data FROM versions WHERE shape=? ORDER BY id DESC LIMIT 1",
            (digest([s["fields"], s["actions"]]),),
        ).fetchone()
        base = bank(s)
        prior = (
            {a: v[0] for a, v in json.loads(row[0])["live"].items() if v and v[0] < len(base[a])}
            if row
            else {}
        )
        return Learner(s, "F", prior)

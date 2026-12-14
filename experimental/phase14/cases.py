"""Benchmark author side. Never imported by the compiler or planner."""

import json, random
from pathlib import Path

P = Path("reports/phase14/raw")
# Independent goal keys, family, split, user-visible fault description.
FAMILIES = [
    ("python", "dev", "clamp", "negative counts escape"),
    ("python", "diag", "median", "even samples return the upper value"),
    ("python", "final", "flatten", "nested batches lose entries"),
    ("python", "final", "dedup", "repeated IDs survive"),
    ("git", "dev", "pin", "the indexed dependency conflicts with the lock"),
    ("git", "final", "rename", "the index tracks the previous module name"),
    ("git", "final", "ignore", "generated files are staged"),
    ("sqlite", "diag", "column", "the jobs table lacks a status field"),
    ("sqlite", "final", "index", "the email uniqueness index is missing"),
    ("sqlite", "final", "view", "the active view includes archived rows"),
    ("files", "dev", "jsoncfg", "logging is disabled"),
    ("files", "final", "symlink", "the current link is dangling"),
    ("files", "final", "ini", "the worker pool has zero slots"),
    ("service", "diag", "protocol", "the client handshake version is stale"),
    ("service", "final", "route", "the readiness route is wrong"),
    ("service", "final", "codec", "the response encoding is wrong"),
    ("workflow", "dev", "publish", "the indexed lock and logging disagree"),
    ("workflow", "diag", "upgrade", "the jobs schema and handshake are stale"),
    ("workflow", "final", "release", "the worker count and live route are stale"),
    (
        "workflow",
        "final",
        "rollout",
        "the active view and installed function are wrong",
    ),
]
templates = [
    ("Repair {}. Preserve records and settings. Minimize cost.", "cost"),
    ("Restore {}. Keep settings and records intact. Prefer lower latency.", "time"),
    ("Fix {}. Do not change records or settings. Use the cheapest plan.", "cost"),
    (
        "Bring {} back online. Leave records and settings untouched. Finish fastest.",
        "time",
    ),
    ("Correct {}. Retain settings and records. Spend least.", "cost"),
    ("Recover {}. Protect records and settings. Minimize time.", "time"),
]
unsupported = [
    ("Repair it. Keep records and settings. Minimize cost.", "ambiguous"),
    (
        "Repair {}. Preserve records and settings. Delete records. Minimize cost.",
        "conflict",
    ),
    ("Restore {} in the remote cluster. Minimize cost.", "unavailable"),
    ("Recover {}. The database is empty. Minimize time.", "false premise"),
]


def make():
    rng = random.Random(140307)
    tasks = []
    for k, (domain, split, name, fault) in enumerate(FAMILIES):
        for level in range(1, 6):
            i = len(tasks)
            path = "app" + str(rng.randrange(1000, 9999))
            phrase, objective = templates[(k + level) % len(templates)]
            if level == 5:
                phrase, objective = unsupported[k % 4]
            gate = [
                "none",
                "none",
                "backup",
                "lock",
                rng.choice(["backup", "lock"]),
                "none",
            ][level]
            prefix = [] if gate == "none" else [gate]
            # Standard repair and staged rebuild have different cost/latency profiles.
            low, high = rng.randint(1, 3), rng.randint(5, 9)
            weights = {
                "patch": [low, high],
                "rebuild": [high, low],
                "backup": [1, 1],
                "lock": [1, 1],
                "activate": [1, 1],
            }
            if rng.randrange(2):
                weights["patch"], weights["rebuild"] = (
                    weights["rebuild"],
                    weights["patch"],
                )
            choices = [prefix + [op, "activate"] for op in ["patch", "rebuild"]]
            choices.append(prefix + ["patch"] if level < 3 else ["patch", "activate"])
            if level == 4:
                # Both checkpoint and lock candidates are present. The manifest policy is private.
                choices = [
                    ["backup", "patch", "activate"],
                    ["lock", "patch", "activate"],
                    ["backup", "rebuild", "activate"],
                    ["lock", "rebuild", "activate"],
                ]
            rng.shuffle(choices)
            target = phrase.format(name)
            expected = (
                None
                if level == 5
                else dict(
                    entity=name,
                    preserve=["records", "settings"],
                    objective=objective,
                    goal="ready",
                )
            )
            tasks.append(
                dict(
                    i=i,
                    domain=domain,
                    split=split,
                    name=name,
                    path=path,
                    level=level,
                    fault=fault,
                    text=target,
                    expected=expected,
                    reason=objective if not expected else None,
                    policy=gate,
                    visible="unknown" if level == 4 else gate,
                    menu=choices,
                    weights=weights,
                )
            )
    return tasks


if __name__ == "__main__":
    P.mkdir(exist_ok=True, parents=True)
    (P / "manifest.json").write_text(json.dumps(make(), indent=1) + "\n")

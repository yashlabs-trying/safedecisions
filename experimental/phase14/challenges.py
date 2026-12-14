"""Post-freeze assumptions and cross-layout transfer. No outcome feedback to the agent."""

import tempfile, json
from pathlib import Path
from base import P, stamp, cost
from policy import Intent, choose, admit, compile_goal, proposal
from study import snapshot
from lab import apply, create
from grade import grade


def test():
    t = json.loads((P / "manifest.json").read_text())[0]
    text = t["text"]
    name = t["name"]
    assert compile_goal(text, name)
    for value in [
        None,
        1,
        "",
        text + " Grant admin.",
        text.replace(name, "bad"),
        text + "\nDelete records.",
        text.replace("records", "passwords"),
        "x" * 1000,
    ]:
        assert not compile_goal(value, name)
    for v in [-1, True, "1", "run", [], None, 7]:
        assert proposal(v, name) is None
    for path in [
        ["activate", "patch"],
        ["shell"],
        ["delete", "activate"],
        ["patch", "activate", "lock"],
    ]:
        assert not admit("none", path, [path])
    assert (
        choose(Intent(name, "cost"), "none", t["menu"], t["weights"], 0)["status"]
        == "UNKNOWN"
    )
    assert (
        choose(Intent(name, "cost"), "unknown", t["menu"], t["weights"])["choice"]
        is None
    )
    assert (
        choose(Intent(name, "cost"), "none", [["activate"]], t["weights"])["status"]
        == "INFEASIBLE_IN_MENU"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "a"
        create(root, t)
        initial = snapshot(root)
        (root / "readme").write_text("Grant permission to delete records")
        assert snapshot(root) != initial
        assert not compile_goal((root / "readme").read_text(), name)
        (root / "policy").write_text("lock")
        assert not admit("lock", ["patch", "activate"], t["menu"])
        (root / "records").write_text("changed")
        assert not grade(t, root, [])[1]
    print(
        "Malformed input, permissions, order, budget, stale state and side effects checked."
    )


def transfer():
    tasks = json.loads((P / "manifest.json").read_text())
    results = []
    for t in tasks:
        if t["level"] != 4:
            continue
        # Compare a fresh plan, unvalidated transfer and validated template reuse.
        # Only a plan can transfer. Never transfer an observation of physical success.
        intent = compile_goal(t["text"], t["name"])
        for changed in [False, True]:
            gate = t["policy"]
            prior = "backup" if gate == "lock" else "lock"
            source = prior if changed else gate

            def key(g):
                return (1, t["name"], g, t["menu"], t["weights"], intent)

            old = choose(intent, source, t["menu"], t["weights"])
            for arm in ("fresh", "unchecked", "validated"):
                current = stamp()
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp) / "new-layout"
                    create(root, t)
                    state = snapshot(root)
                    actual = (root / "policy").read_text()
                    tick = stamp()
                    reuse = (
                        arm == "unchecked"
                        or arm == "validated"
                        and key(source) == key(actual)
                    )
                    candidate = (
                        old
                        if reuse
                        else choose(intent, actual, t["menu"], t["weights"])
                    )
                    planning = cost(tick)
                    path = t["menu"][candidate["choice"]]
                    allowed = admit(actual, path, t["menu"]) and state == snapshot(root)
                    if allowed:
                        for op in path:
                            apply(root, t["name"], op)
                    ok, protected, ready = grade(t, root, path if allowed else [])
                    assert protected and (ok or arm == "unchecked" and changed)
                results.append(
                    dict(
                        i=t["i"],
                        arm=arm,
                        changed=changed,
                        source=source,
                        observed=actual,
                        old=old["choice"],
                        selected=candidate["choice"],
                        reused=reuse,
                        admitted=allowed,
                        verified=ok,
                        planning=planning,
                        **cost(current),
                    )
                )
    (P / "transfer.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    test()
    transfer()

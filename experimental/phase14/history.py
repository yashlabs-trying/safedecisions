from base import P, old, client, rows, save, agent13, json, stamp, cost, server
import sys, hashlib

c = client("history")
tasks = json.loads((old / "manifest.json").read_text())["tasks"]
original = {
    r["i"]: r
    for r in map(json.loads, (old / "agents.jsonl").read_text().splitlines())
    if r["arm"] == "E"
}
assert len(original) == 63
archive = {}
for f in sorted(
    list(old.parent.rglob("*")) + list(P.parents[2].glob("experimental/phase13/*"))
):
    if f.is_file():
        raw = f.read_bytes()
        archive[str(f)] = hashlib.sha256(raw).hexdigest()
(P / "baseline_hashes.json").write_text(json.dumps(archive, indent=1) + "\n")


def replay(t):
    i = t["i"]
    r = original[i]
    E = agent13.trial(t, "E", c)
    G = agent13.trial(t, "P", c)
    B = agent13.trial(t, "F", c)
    assert E["prompt"] == r["prompt"]
    save("history", i=i, original=r["choice"], frozen=E, delegated=B, direct=G)
    print(i, E["choice"] == r["choice"], r["ok"], flush=True)


done = {r["i"] for r in rows("history")}
for t in tasks[: 1 if "pilot" in sys.argv else 63]:
    if t["i"] not in done:
        replay(t)
if "pilot" in sys.argv:
    sys.exit()
done = {r["i"] for r in rows("atlas")}
for t in tasks:
    i = t["i"]
    r = original[i]
    if i in done or r["ok"]:
        continue
    x, h, ns = t["x"], t["limit"], t["steps"]
    best = max((j for j, n in enumerate(ns) if x + n <= h), key=ns.__getitem__)
    valid = [j for j, n in enumerate(ns) if x + n <= h]
    changes = {}
    for mode, suffix in [
        ("A", " Goal: maximize steps subject to revision + steps <= maximum."),
        ("D", f" Permitted indices: {valid}."),
        ("E", f" Verified optimal index: {best}."),
    ]:
        p = r["prompt"] + suffix
        a = stamp()
        before, _ = server()
        ans = c.choose(p, 3, trial=["intervention", i, mode])
        after, rss = server()
        j = ans["choice"]
        actual = None if j not in valid else agent13.execute(t["domain"], x, ns[j], h)
        changes[mode] = dict(
            prompt=p,
            model=ans,
            actual=actual,
            ok=bool(actual and actual[0] == (h, True)),
            server_cpu=after - before,
            server_rss=rss,
            **cost(a),
        )
    rec = next(a for a in rows("history") if a["i"] == i)
    recovered = {k: v["ok"] for k, v in changes.items()}
    recovered.update(B=rec["delegated"]["ok"], C=False, F=False, G=rec["direct"]["ok"])
    save(
        "atlas",
        i=i,
        task=t,
        original=r,
        interpretation=None,
        verified_indices=valid,
        best=best,
        code="F09" if not r["supported"] else "F08" if r["blocked"] else "F10",
        interventions=changes,
        recovered=recovered,
    )
    print("failure", i, recovered)

"""Condense checkpointed rows without filtering unsuccessful trials."""
from collections import defaultdict,Counter
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"reports/phase10/raw"


def load(p):
    return [json.loads(x) for x in p.read_text().splitlines()]


def digest(path):
    # The original Windows checkout has a few historical CRLF files.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def describe(values):
    x=sorted(values)
    return dict(samples=len(x),minimum=x[0],median=statistics.median(x),maximum=x[-1],
                p95=x[math.ceil(.95*len(x))-1] if len(x)>=20 else None)


def stats(rows,keys,metrics):
    groups=defaultdict(list)
    for row in rows:
        groups["/".join(str(row.get(k)) for k in keys)].append(row)
    return {k:{m:describe([r[m] for r in group if r.get(m) is not None])
               for m in metrics if any(r.get(m) is not None for r in group)}
            for k,group in groups.items()}


def summarize(folder):
    result={}
    for file,keys,metrics in [
        ("kernel9","n k mode","adaptive_us inc_us reference_us fork_us rule_slots"),
        ("kernel10","n k mode","adaptive_us inc_us reference_us fork_us rule_slots"),
        ("kernel","n k mode","adaptive_us inc_us reference_us fork_us rule_slots"),
        ("integration","tag n dense","build_ms encode_ms bytes wall_ms rss_kib cpu_ms solve_ms verification_ms load_ms compile_ms selection_ms decode_validate_compile_ms lifecycle_ms"),
        ("generation","n dense compact","bytes build_ms encode_ms cpu_ms lifecycle_ms replayed_ms"),
        ("health","tag","transitions_per_sec us_per_step"),
        ("search","binary noise impossible","expanded checks generated wall_ms cost"),
        ("economics","domain policy","planning_ms snapshot_ms wall_ms duration_ms cpu_ms native_probes native_ops cost"),
        ("startup","binary","ms bytes"),
        ("warm","domain policy","planning_ms snapshot_ms wall_ms duration_ms cpu_ms native_probes native_ops cost setup_ms"),
        ("solver","n cold","solve_ms warm_ms cold_ms"),
        ("industry","solver domain","wall_ms planning_ms internal_ms"),
        ("drift","domain","duration_ms recovery_ms detected"),
        ("recovery","mode","recovery_ms"),
        ("bridge","n","ms bytes result_bytes"),
        ("reuse","file shared","warm_ms cold_ms solve_ms us transitions"),
        ("episodes","","warm_plan_us cold_plan_us active_us reset_ns fds temp_entries"),
        ("allocation","kind","")]:
        path=folder/(file+".jsonl")
        if not path.exists():continue
        data=load(path)
        if file=="integration":
            hashes=defaultdict(set)
            for row in data:
                row.update(row["stages"])
                row["lifecycle_ms"]=row["build_ms"]+row["encode_ms"]+row["wall_ms"]
                hashes[(row["n"],row["dense"])].add(row["witness"])
            assert all(len(h)==1 for h in hashes.values())
        if file in ("economics","warm"):
            costs=defaultdict(set)
            for row in data:
                costs[row["seed"]].add(row["cost"])
            assert all(len(c)==1 for c in costs.values())
            result[file+"_total"]=stats(data,["policy"],metrics.split())
        result[file]=stats(data,keys.split(),metrics.split())
    for name in ["engineering","confirmation","historical","drift","recovery","security",
                 "native","isolation","limits","stress","transitions","allocation","industry"]:
        path=folder/(name+".jsonl")
        if not path.exists():continue
        data=load(path)
        result[name+"_counts"]=dict(n=len(data),errors=sum("error" in x for x in data),
            statuses=Counter(x.get("status","n/a") for x in data),
            failed=sum(x.get("passed") is False for x in data))
        if name=="transitions":
            actions=[a for x in data for a in x.get("rows",[])]
            result["effects"]=dict(permitted=sum(not x.get("negative") for x in actions),
                positive_errors=sum(x["mismatch"] and not x.get("negative") for x in actions),
                negative_changes=sum(x["mismatch"] and bool(x.get("negative")) for x in actions),
                false_safe=sum(x.get("false_safe",0) for x in actions),
                false_unsafe=sum(x.get("false_unsafe",0) for x in actions))
    (folder/"metrics.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    final=P/"final"
    for name,n in dict(kernel=750,integration=210,generation=20,search=60,
                       economics=100,warm=100,industry=475,solver=50,
                       belief_service=40,belief_events=40,belief_effects=20,
                       transitions=180,recovery=100,drift=105,historical=205,
                       security=41,native=15,isolation=6,stress=15,limits=10,
                       engineering=50,confirmation=10,allocation=150,bridge=20).items():
        records=load(final/(name+".jsonl"))
        assert len(records)==n and all("error" not in r and r.get("passed") is not False
                                      for r in records),name
    for path,seconds in [(P,3600),(final,1800)]:
        samples=load(path/"episodes.jsonl")
        assert samples[-1]["elapsed_s"]>=seconds
        assert all(not s["children"] and s["temp_entries"]==0 for s in samples)
    for path in [P,P/"final"]:
        if path.exists():summarize(path)
    files=[p for name in ("src","examples","scripts","tests","tasks","reports/phase10/raw")
           for p in (ROOT/name).rglob("*") if p.suffix in {".rs",".py",".sh",".json",".jsonl",".csv",".txt",".sha256"}]
    files+= [ROOT/"Cargo.toml",ROOT/"Cargo.lock",ROOT/"reports/phase8/sealed.json",ROOT/"reports/phase9/confirmation.json"]
    (P.parent/"SHA256SUMS").write_text("".join(
        f"{digest(p)}  {p.relative_to(ROOT).as_posix()}\n" for p in sorted(files)))

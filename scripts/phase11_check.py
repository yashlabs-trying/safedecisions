"""Run after all experiments. Fail closed on truncated traces or divergent outcomes."""
from pathlib import Path
import json
import statistics as st
import re

root=Path(__file__).resolve().parents[1]/"reports/phase11/raw"
def rows(path):
    return list(map(json.loads,(root/(path+".jsonl")).read_text().splitlines()))

def timing(path):
    text=(root/(path+".time")).read_text()
    assert "Exit status: 0" in text
    user,system,peak=[float(re.search(k+r".*?: ([0-9.]+)",text)[1]) for k in
                      ["User time","System time","Maximum resident"]]
    return dict(cpu_s=user+system,peak_kib=peak)

def sustain(label,n):
    path=f"{label}/isolated/sustain{n}"
    a=rows(path)
    t=timing(path)
    last=a.pop()
    assert len(a)==100 and last["episodes"]==1000000
    assert sum(x["references"] for x in a if x["completed"]==500000)==10000
    rss=[r["rss_kib"] for r in a]
    return dict(**t,**last,eps=1000000/last["elapsed_s"],first_kib=rss[0],last_kib=rss[-1],
                estimated_mib_seconds_per_1000=st.mean(rss)*last["elapsed_s"]/1024000)

summary={}
for label in ["A","F"]:
    a=rows(label+"/transitions")
    effects=[r for x in a for r in x["rows"]]
    positive=[r for r in effects if not r.get("negative")]
    assert len(positive)==1299 and len(effects)==1479
    assert not any(r["mismatch"] for r in positive)
    assert not any(r.get("false_safe") or r.get("false_unsafe") for r in effects)
    historical=json.loads((root/label/"assignment_fidelity.json").read_text())
    assert historical["cases"]==10000 and historical["historical_disagreement"]==0
    assert historical["historical_rejected"]==historical["deletions_rejected"]==165
    tests=(root/label/"tests.txt").read_text()
    assert "FAILED" not in tests
    passed=sum(map(int,re.findall(r"test result: ok. (\d+) passed",tests)))
    assert passed>=(62 if label=="A" else 68)
    search=rows(label+"/search")
    assert len(search)==60
    assert all(r["expanded"]==(805 if r["binary"]=="rc" else 5)
               for r in search if r["noise"]==10 and not r["impossible"])
    summary[label]=dict(tests=passed,permitted=len(positive),negative=180,
                        forced_changes=sum(r["mismatch"] for r in effects),
                        single=sustain(label,1),parallel=sustain(label,2))
    for n in [500,10000]:
        for fast in ([False,True] if label=="F" else [False]):
            data=[x for x in rows(label+"/prepare") if x["fast"]==fast and x["n"]==n]
            assert len(data)==10
            summary[label][f"prepare_{n}_{fast}"]={k:st.median(r[k] for r in data)
                for k in ["build_ms","encode_ms","cli_ms","total_ms","replayed_ms","rss_kib"]}
assert len({tuple(r[k]["digests"]) for r in summary.values() for k in ("single","parallel")})==1
assert rows("A/episodes")[-1]["episodes"]==540100
batch=rows("F/batch")
assert len(batch)==80 and sum(r["status"]=="VERIFIED_SUCCESS" for r in batch)==60
assert all(r["status"]=="UNKNOWN" for r in batch if r["n"]==0)
assert len({s.split()[0] for s in (root/"variants.sha256").read_text().splitlines()})==7
for label in "ABCDEFG":
    path=label+("/isolated" if label in "AF" else "")+"/profile"
    data=rows(path)
    assert len(data)==107 and all(r.get("released",True) for r in data)
    for r in data:
        if "trace" in r:
            assert ("counts" in r)==(label in "DFG")
            if label in "DF":
                assert r["counts"][0]==r["consecutive_duplicates"]
            if label=="G":
                assert r["counts"]==[0,1]
    summary.setdefault(label,{})["profile"]=timing(path)
    summary[label]["profile"]["median_ns"]={str(n):{r["kind"]:r["p50_ns"] for r in data
        if r["n"]==n and "kind" in r} for n in (10,100,1000,10000,100000,1000000)}
(root/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")

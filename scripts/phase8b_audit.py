"""Generate an offline inventory and repeatable baseline on Linux. No remote advisory queries."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports/phase8b"
RAW=OUT/"raw"
CATEGORIES={"assign":"B","bench":"F","taskgen":"F","compile":"H","exec":"H","expr":"H",
            "verify":"H","main":"H","value":"H","state":"B","ir":"H","lib":"A","search":"B"}
CASES=[
    ("tail",dict(terminations=["x == 1"]),["checkplan","--actions","finish();bad()"]),
    ("terminal",dict(terminations=["x == 1"]),["reach","--forbidden","x == 1","--horizon","1"]),
    ("initial",dict(invariants=["x > 0"]),["checkplan","--actions","finish()"]),
    ("cost",dict(actions=[{"name":"credit","cost":-1}]),["compile","--json"]),
    ("unknown",dict(actions=[{"name":"hidden","require":["false"]}]),["compile","--json"]),
]
def measure(label,root,binary):
    RAW.mkdir(exist_ok=True,parents=True)
    src=[]
    for folder in ["src","tests","scripts","examples"]:
        for p in sorted((root/folder).rglob("*")):
            if p.suffix not in {".rs",".py",".sh"}:
                continue
            s=p.read_text()
            group="production" if folder=="src" else ("tests" if folder=="tests" else "harness")
            src.append(dict(file=str(p.relative_to(root)),group=group,
                            category=CATEGORIES[p.stem] if folder=="src" else "F",
                            lines=len(s.splitlines()),public=len(re.findall(r"(?m)^\s*pub (?:fn|struct|enum|trait|mod) ",s)),
                            sha256=hashlib.sha256(s.encode()).hexdigest()))
    result=dict(files=src,binary_bytes=binary.stat().st_size,
                sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),probes=[],startup_ms=[])
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"domain.json"
        for name,change,args in CASES:
            spec=dict(name="audit",variables=[dict(name="x",type="int",default=0)],
                      actions=[dict(name="finish",effects=[dict(target="x",value="1")]),
                               dict(name="bad",requires=["false"])])
            path.write_text(json.dumps(spec|change))
            p=subprocess.run([binary,args[0],path,*args[1:]],timeout=5,text=True,capture_output=True)
            result["probes"].append(dict(name=name,status=p.returncode,stdout=p.stdout,stderr=p.stderr))
        for _ in range(15):
            t=time.perf_counter()
            p=subprocess.run([binary,"--help"],timeout=5,capture_output=True)
            assert p.returncode==2
            result["startup_ms"].append((time.perf_counter()-t)*1000)
    for group in ["production","tests","harness"]:
        result[group]=sum(x["lines"] for x in src if x["group"]==group)
    (RAW/f"{label}.json").write_text(json.dumps(result,indent=2))
    print(label,result["production"],result["binary_bytes"],[(x["name"],x["status"],x["stdout"][-55:]) for x in result["probes"]])


def sbom():
    meta=json.loads(subprocess.check_output(["cargo","metadata","--locked","--offline","--format-version","1"]))
    packages=tomllib.loads((ROOT/"Cargo.lock").read_text())["package"]
    for pkg in packages:
        m=next(x for x in meta["packages"] if x["name"]==pkg["name"])
        pkg.update(license=m["license"],description=m["description"],repository=m["repository"],
                   direct=pkg["name"] in ["serde","serde_json"],targets=[t["kind"] for t in m["targets"]])
    (RAW/"cargo-sbom.json").write_text(json.dumps(packages,indent=2))


if __name__=="__main__":
    label,path,binary=sys.argv[1:]
    measure(label,Path(path),Path(binary).resolve())
    sbom()

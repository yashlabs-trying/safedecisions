"""Record license evidence from installed distributions and Cargo's offline resolver."""
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import sqlite3
import subprocess

from packaging.requirements import Requirement
from phase8b_audit import RAW


def output(*cmd):
    return subprocess.check_output(cmd,text=True,timeout=20).strip()


def packages():
    todo=["ortools"]
    seen={}
    while todo:
        name=todo.pop()
        if name in seen:
            continue
        dist=metadata.distribution(name)
        fields=dist.metadata
        deps=[]
        for spec in dist.requires or []:
            req=Requirement(spec)
            if not req.marker or req.marker.evaluate({"extra":""}):
                deps.append(req.name)
                todo.append(req.name)
        seen[name]=dict(version=dist.version,license=fields.get("License-Expression") or
                        (fields.get("License") or "").split("\n")[0][:100] or
                        [x for x in fields.get_all("Classifier",[]) if x.startswith("License")],
                        dependencies=deps,purpose=fields.get("Summary"))
    return seen


def main():
    check=subprocess.run(["cargo","tree","--locked","--offline","--duplicates"],text=True,
                         capture_output=True,timeout=20,check=True)
    metadata=json.loads(output("cargo","metadata","--offline","--locked","--format-version","1"))
    texts={}
    for pkg in metadata["packages"]:
        directory=Path(pkg["manifest_path"]).parent
        for path in directory.glob("LICENSE*"):
            if not path.is_file():
                continue
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            texts.setdefault(digest,dict(packages=[],text=path.read_text(errors="replace")))["packages"].append(
                pkg["name"]+"/"+path.name)
    report=dict(git=output("git","--version"),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                rustc=output("rustc","--version"),cargo=output("cargo","--version"),
                cargo_duplicates=check.stdout,solver=packages(),licenses=texts)
    (RAW/"dependencies.json").write_text(json.dumps(report,indent=2))


if __name__=="__main__":
    main()

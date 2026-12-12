"""Run replays under a distinct raw directory. Existing JSONL rows are checkpoints."""
import json
import signal
import sys

from phase8b_audit import RAW
import phase8_run as engineering
import phase8_regression as history
import phase8_fidelity as fidelity
import phase8_recover as recovery
import phase8_compare as comparison
import phase8_scale as scale
import phase8_checks as checks
import phase8_contract as contract

for module in [engineering,history,fidelity,recovery,checks,comparison,contract]:
    module.RAW=RAW
scale.OUT=RAW


def repeat(path,rows,key,run):
    path=RAW/path
    completed={key(r) for r in map(json.loads,path.read_text().splitlines())} if path.exists() else set()
    with path.open("a") as f:
        for item in rows:
            if key(item) in completed:
                continue
            signal.alarm(45)
            try:
                result=run(item)
            finally:
                signal.alarm(0)
            print(json.dumps(result),file=f,flush=True)


def main():
    signal.signal(signal.SIGALRM,engineering.timeout)
    RAW.mkdir(parents=True,exist_ok=True)
    for name in sys.argv[1:]:
        print(name,flush=True)
        if name=="history":
            history.run()
        elif name=="controls":
            (RAW/"negative_controls.json").write_text(json.dumps(checks.checks(),indent=2))
            contract.test()
        elif name=="engineering":
            repeat("engineering.jsonl",json.loads((engineering.OUT/"sealed.json").read_text()),
                   lambda t:t["id"],engineering.run)
        elif name=="confirmation":
            repeat("confirmation.jsonl",json.loads((RAW.parent/"confirmation.json").read_text()),
                   lambda t:t["id"],engineering.run)
        elif name=="scale":
            scale.main(str(engineering.BIN),"audited")
        elif name=="recovery":
            rows=[dict(id=i,event=e,mode=m,seed=60100+100*r+i) for r in range(5)
                  for i,e in recovery.EVENTS.items() for m in (["local","full"] if r%2 else ["full","local"])]
            repeat("recovery.jsonl",rows,lambda t:(t["seed"],t["mode"]),
                   lambda t:recovery.test(recovery.case(t["id"],t["seed"]),t["event"],t["mode"]))
        elif name=="fidelity":
            fidelity.main()
        elif name=="comparison":
            comparison.main()
        elif name=="industry":
            import phase8_industry as industry
            industry.RAW=RAW
            industry.main()
        else:
            raise ValueError(name)


if __name__=="__main__":
    main()

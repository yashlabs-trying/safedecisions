"""Fixed qualification inputs. The planner sees only the compiled domain."""
import json
from pathlib import Path
import random

OUT = Path(__file__).resolve().parents[1]/"reports/phase8"
DOMAINS = ["git","db","http","fs","cross"]
NAMES = """
dependent-integration branch-order merge-abort dependency-cycle contract-alignment multi-module
rollback preserve-concurrent-branch cherry-pick-abort minimum-cost-integration
migration foreign-key-order composite-key preserve-data unique-conflict transaction-order
partial-failure backward-compatible concurrent-update impossible-migration
startup upgrade port-conflict failed-health capacity staged-restart interrupted-start rollback
termination minimum-cost-start
config-order consistency interrupted-update version-skew atomic-replacement concurrent-edit
regeneration rollback unsupported-link minimum-cost-repair
schema-upgrade incompatible-client failed-release-rollback simultaneous-drift service-failure
dependency-conflict concurrent-ref partial-failure minimum-cost-upgrade impossible-capacity
""".split()


def case(i, seed):
    rng = random.Random(seed)
    domain = DOMAINS[(i-1)//10]
    count = rng.randint(5,7)
    parents = [[]]+[sorted(set([j-1,rng.randrange(j)])) for j in range(1,count)]
    target = 1 if i in (7,18,28,38,43) else 2
    return dict(id=i, name=NAMES[i-1], domain=domain, seed=seed, target=target,
                parents=parents, tenants=rng.randint(3,12),
                integrated=["library"] if i in (2,9,48) else ["contract"] if i==5 else [],
                ordered=i in (2,3,6,8,41,42,45),bundle=i in (1,7,10,41,43,49),
                port_cost=rng.randint(1,4),
                interrupt={3:"merge",9:"cherry-pick",48:"cherry-pick"}.get(i),
                upgrade=i in (22,26,28), cycle=i in (4,46), partial=i in (12,15,17,19,44,48), duplicates=i in (15,17,19,48),
                linked=i in (15,44), backup=i in (32,38,40,43),
                missing={32:"manifest",35:"settings",38:"generated"}.get(i),
                write_cost=rng.randint(1,4),
                updated={33:1,34:1,37:2,48:1}.get(i,0),
                pending=i in (33,35,37,40,48),
                occupied=i in (23,30,49), fault=1 if i in (24,26) else None,
                capacity=count-int(i==50), running=(
                    count if i in (22,24,26,28,29,41,42,43,45,47) else
                    count-2 if i in (25,27) else 0),
                event={8:"ref",19:"db",29:"exit",36:"edit",44:"both",45:"exit",47:"ref"}.get(i),
                bundle_cost=2 if i in (10,49) else rng.randint(4,7),
                lock_schema=i==20, unsupported=i==39,
                expected="unsupported" if i==39 else "infeasible" if i in (4,20,46,50) else "feasible",
                horizon=48, budget=15000, timeout=45,
                difficulty="high" if domain=="cross" or i in (3,9,15,19,24,29,36) else "medium")


def development():
    for i in (1,3,9,11,15,18,21,24,29,33,41,43,48):
        t = case(i,100+i)
        t["id"] = -i
        yield t


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"sealed.json").open("x") as f:
        json.dump([case(i,811000+i*71) for i in range(1,51)],f,indent=2)

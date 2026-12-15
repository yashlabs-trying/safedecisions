# Two-Memory Architecture Results

Curriculum: 60 environments (6 repeated mechanism families ×8 parameter/initial variants +6 misleadingly similar +6 changed-after-deployment), frozen in worker script; environment observations/actions only, no oracle rules given to discovery.

| Configuration | Wall (60 env) | Reuse count | Complete trajectories | Mean cold/discovery actions | Mean validation actions | Negative-transfer rejections |
|---|---:|---:|---:|---:|---:|---:|
| Cold discovery baseline | 4.86s | 0 | 54/60 | 89.5 | 18.3 | 0 |
| Exact rule cache | 2.83s | 18 | 56/60 | 64.3 | 20.9 | 10 |
| Parameterized/schema reuse, no Stitch | 0.82s | 41 | 56/60 | 27.0 | 27.6 | 50 |
| Stitch abstraction library | same observation reuse as parameterized | — | — | — | — | — |
| Stitch + adversarial validation (persistent) | 0.095s new process | 52 | 56/60 | 9.9 | 29.2 | 74 |

- Persistent process restart loaded memory and reused 52/60 candidates at 0.095s; this required experimental pickle serialization of models; production `to_rule_json` has no parser, so JSON-only persistence is a real gap.
- Stitch itself compressed the learned rule corpus by 1.647× (5 inventions, 7ms), but in our implementation **did not reduce observations beyond simple schema/parameterized reuse**; the large gains come from exact/parameterized caching and validation, not abstraction learning.
- 6/60 changed-after-deployment environments still fail (cold discovery cannot model the internal behavior change; memory cannot repair without drift observations); misleadingly similar environments produced negative-transfer candidates that audit often rejected (counts above), but 5/6 misleadingly similar envs eventually completed on parameter memory because they share prompt behavior; this is a scope caveat.

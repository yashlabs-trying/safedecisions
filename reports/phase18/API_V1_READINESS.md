# API V1 Readiness

Declared supported scope: flat fully observed deterministic typed state, compact visible mechanisms, small state/alphabet, no hidden arithmetic, no relational constraints; cvc5-assisted optional arithmetic synthesis; no persistent production memory.

| Target | Measured | Verdict |
|---|---|---|
| Runtime LLM calls | 0 everywhere | PASS |
| Automatic unfamiliar construction 80%+ | V2 46.7%; V3 baseline38.9%; combined V3 subset38.9% (7/18) | FAIL |
| Strict 80-step completion 95%+ | V2 47.5%; V3 14/36; combined subset7/18 | FAIL |
| Individual transition accuracy 99.95%+ | V3 baseline qualified99.44% but coverage66.7%; V2 raw/qualified lower; no sufficient evidence | FAIL/PARTIAL |
| Silent hallucinations <0.1% | V3 qualified silent0.56%; Phase17-Q V2 4–11%; no research fix | FAIL |
| Useful coverage 90%+ | V3 66.7%; V2 ~81% Phase17-Q | FAIL/PARTIAL |
| Invalid adapter detection 95%+ | Phase17-Q original30/30; independent observable16/16 active; not improved by workers; no V3 scale | CONDITIONAL/PARTIAL |
| Automatic knowledge accumulation | Stitch curriculum only; not integrated V2/V3 production | FAIL/NOT DEMONSTRATED |
| End-to-end 3× economics | Stitch ~51× curriculum wall only; research tracks no full lifecycle; cvc5 offline; RALib heavy | FAIL/PARTIAL |
| Core correctness regression | 68/68 Phase17-Q; no core changes | PASS |

**API V1: NO GO.** No release target is demonstrated on fresh V3 with sufficient evidence. RALib/cvc5/Stitch remain research components.

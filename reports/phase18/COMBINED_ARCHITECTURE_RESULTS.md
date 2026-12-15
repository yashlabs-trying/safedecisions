# Combined Architecture Results

Branch `research/phase18-combined-candidate` at `757554f`, created **after** V3 manifest freeze (`53f6088`). Implemented only one justified pair: **cvc5 synthesis + Phase17 model selector** on V3 arithmetic/role/token subset (18 envs). RALib, Stitch, full E–H combinations were not integrated; mark:

| Config | Architecture | Status | Result |
|---|---|---|---|
| A | Phase17 baseline | TESTED (V3 36) | 14/36 exact80; subset18 baseline6/18 |
| B | RALib-inspired discovery | **UNTESTED/BLOCKED** | no V2/V3 bridge; native hidden-register only |
| C | cvc5 synthesis | TESTED subset18 | poly88.54%, token95.63%, role99.17% heldout; resolved0/6,0/6,4/6 |
| D | Stitch memory | NOT TESTED on V3; curriculum test elsewhere | curriculum 56/60 memory vs54/60 cold, 9× fewer actions |
| E | RALib+cvc5 | UNTESTED/BLOCKED | RALib bridge missing |
| F | RALib+Stitch | UNTESTED/BLOCKED | bridge missing |
| G | cvc5+Stitch | UNTESTED | no integrated cvc5-rule/Stitch memory format |
| H | All | UNTESTED | not justified without E–G |
| C+A selector | cvc5+Phase17 selected by independent validation | TESTED subset18 | **7/18 exact80** vs baseline6/18; poly mean88.54, token96.25, role100; wall99.2s |

Combining cvc5 with Phase17 produced a small measurable improvement on fresh V3 arithmetic/token environments without harming role mechanisms in this subset. It did not resolve poly or token environments exactly; no hidden/SQLite gain. The result is conditional/early, not evidence that independent improvements add generally.

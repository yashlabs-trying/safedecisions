# cvc5 Native Reproduction

```
/Users/.../.cache/phase18-cvc5-venv/bin/python examples/api/python/quickstart.py
/Users/.../.cache/phase18-cvc5-venv/bin/python examples/api/python/sygus-fun.py
```
- quickstart: expected sat/unsat reproduced; values x=y=1/6, x-y=0; unsat core size 3.
- sygus-fun: max/min solutions synthesized via SyGuS grammar (`ite (<= y x) x y`), as expected.
- Version: cvc5 1.5.0; commit above; no build-time instrumentation. Raw `research/cvc5/raw/native_reproduction.json`.

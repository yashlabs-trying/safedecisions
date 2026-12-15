# Research Architecture

Three isolated worker worktrees from `846f330`:
- RALib: cloned `LearnLib/ralib` at `599e3d5...` (Apache-2.0), Maven build, native tests, custom Java hidden-register harness.
- cvc5: cloned `cvc5/cvc5` at `c38100e...` (modified BSD), Python cvc5 1.5.0 wheel, SyGuS/verification experiments.
- Stitch: cloned `mlb2251/stitch` at `350804b...` (MIT), Rust release build, native compression, two-memory curriculum.

Coordinator: Phase17-Q baseline/V2 provenance, fresh sealed V3 benchmark, comparative audit, combined candidate. Implementations were developed/tested independently in worktrees; worker results were frozen/committed before V3 exposure; no worker saw V3 ground truth or combined results before freeze. No production implementation changes.

Common interfaces: V2/V3 observations/actions only; discovery uses Phase17 `discover_environment`; no LLM; no paid API. Resource tracks: RALib/JVM ~0.3GB native, cvc5 low CPU/44MB venv, Stitch ~26MB native/≤1.2MB memory artifacts; all within 16GB.

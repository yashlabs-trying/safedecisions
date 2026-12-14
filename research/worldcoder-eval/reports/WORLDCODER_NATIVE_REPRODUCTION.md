# WorldCoder Native Reproduction and Runtime Qualification

## 1. Install and runtime

- Official repository cloned to `upstream/WorldCoder` at commit `9d9fc8d55b7537e2cc1e667a13185a0f2c9d9404` (MIT; license preserved).
- Official `requirements.txt` lists older pinned NumPy/Gymnasium/MiniGrid/OpenAI stack. Full `pip install -r requirements.txt` **failed** at `visdom==0.2.4` (build backend calls missing `pkg_resources`; Python 3.11 isolated venv). The required WorldCoder runtime subset was installed with compatible pins (NumPy 1.26.4, gymnasium 0.29.1, minigrid 2.3.1, gym 0.26.2, openai 1.17.1, httpx 0.27.0, pydantic 2.7.0, sqlalchemy 2.0.29, dill 0.3.8, tiktoken 0.6.0, nltk 3.8.1, python-git-info 0.8.3, pyflakes, matplotlib, pillow, pygame, scipy). Initial attempt with newer httpx 0.29 failed `OpenAI()` (`unexpected keyword argument 'proxies'`), fixed by pinning httpx/httpcore as in official requirements.
- Runtime imports/CLI help verified from Python 3.11.17 venv. `nltk` stopwords/punkt downloaded at first import; `tiktoken` gpt-4 encoding fetched successfully.
- Local provider: Ollama daemon with `qwen2.5-coder:1.5b` (986 MB) and `qwen2.5-coder:7b` (4.7 GB) pulled locally ($0 API). WorldCoder's `llm_utils.py` hardcodes `OpenAI()` with default `gpt-4`, `temperature=1.0`, GPT-4 tokenizer (`tiktoken.encoding_for_model('gpt-4')`) and GPT-4 `logit_bias` token IDs (`avoid_words.json`). We pointed `OPENAI_BASE_URL` at an experimental localhost shim forwarding to Ollama `/v1/chat/completions`, stripping unsupported `logit_bias`, optionally capping `max_tokens` (1400) and enforcing hard request caps, while logging prompts/responses/tokens. This shim is **not** part of upstream WorldCoder.

## 2. Documented experiment check: `--env sokoban`

Documented command:
```
python -m worldcoder.learn --env sokoban --seed 0 --max_llm_requests 500
```
Tiny bounded check (`--max_llm_requests 1 --episodes 1 --length 1 --no_curri`) exited **rc=1** with `NotImplementedError` at `worldcoder/envs/__init__.py:24` (`get_env_args`). Only `minigrid` is registered in `ENV_CLASS` (`envs/__init__.py:8-10`); `gym-sokoban` is a requirement but no wrapper exists. The README's documented experiment is therefore **not runnable upstream** without writing a new environment adapter.

## 3. Native MiniGrid bounded runs

Strict limits: `MiniGrid-Empty-5x5-v0`, `--no_curri --seed 0 --length 8 --episodes 1 --llm_max_step_num 1 --minimum_buffer_size 2 --llm_model_name qwen2.5-coder:1.5b --planner-budget 80 --planner-max-depth 3 --synthesis_budget 45`, hard shim request cap 6/8.

| Run | rc / timeout | LLM calls | Tokens (prompt/completion/total) | learn steps | world_model dumps | evaluations | planning attempts | Notes |
|---|---:|---:|---|---:|---:|---:|---:|---|
| `minigrid_minimal` (`--no_plan_obj_flag`) | 1 / False | 6 | 12466/5434/17900 | 5 | 3 | 6 | 2 | ended `openai.RateLimitError` 429 from hard request cap; generated `transit.py` remained template (`raise NotImplementedError`) |
| `minigrid_default_plan_obj` (default plan objectivity) | 1 / False | 0 | 0/0/0 | 3 | 1 | 4 | 1 | 0 new LLM calls because upstream SQLite cache (`full_llm_cache.db`) returned prior responses |

Evidence preserved under `traces/native_repro/` (stdout/stderr, shim call logs, output directories, `world_models/*/transit.py`, `reward.json`, `transit_logs.dill`, experience/env buffers). In `minigrid_minimal`, the first LLM reply contained prose only (no code fence; 264 completion tokens), so `extract_code_blocks` produced nothing and the template `raise NotImplementedError` remained. Later refinement requests also failed to yield a working transition. The run crashed rc=1 when the shim enforced the request cap because upstream `llm_utils.py` has no retry/error handling (`# TODO: handle Error and Retry`, line 111); `max_llm_requests` is only checked at outer episode/step boundaries, not inside synthesis.

## 4. Mechanism verification checklist

| Claimed mechanism | Verified in source? | Verified in bounded native run? | Notes |
|---|---|---|---|
| Collects environmental observations | Yes (`learn.py:139-144`; `Env.step`) | Yes (5 learn steps logged; gameplay states) | Observation is hand-extracted MiniGrid object dict |
| Synthesizes executable transition functions | Yes (`init_transit`, `refine_transit`) | **No executable transition produced** by local 1.5B in native run | World model dumps contain template only; pipeline attempted synthesis |
| Evaluates candidate world models | Yes (`evaluator.py`) | Yes (6 `Evaluating code using experiences` logs; success ratios logged) | Evaluation only on stored experiences |
| Plans using generated models | Yes (`Agent.act` → MCTS planner) | Partially: 2 planning attempts logged, failed due non-executable model → random actions | Planner MCTS runs with `BM25RewardFunc` fake reward |
| Learns reward functions | Yes (`init_reward`, `refine_reward`, `guess_reward`) | Yes calls attempted; generated reward code did not match; no working reward model | Reward code per mission dict |
| Optimistic exploration | Yes (`mcts.py:BM25RewardFunc`; `refine_to_plan.py`; `RefineToPlanTRAction`) | Source verified; native plan-object path invoked in default run (1 planning attempt) but no successful model to optimize | Optimism edits model without new reality evidence; our deterministic B/J tests isolate its behavior |
| Revises incorrect programs | Yes (`RefineTransitAction`, `RefineRewardAction`, `RefineToPlanTRAction`) | Yes (3 world-model dumps across 5 steps) | Refine prompts doubled LLM requests in code; revisions appended/deduped code |
| Reuses previously acquired knowledge | Yes (`--load`, `Agent.load_full`, `guess_reward` nearest mission, env curriculum, caches) | Partially: second native run reused cached LLM responses (0 new calls); no real cross-env transfer executed in bounded archive run | Upstream cache persistence is not validation; see Test G deterministic transfer pair evidence |

## 5. Native conclusion

The WorldCoder runtime installs and its pipeline mechanics run, but with the sanctioned $0 local model and strict request budget it did **not** synthesize a working native MiniGrid world model. The documented sokoban command is broken; README requirements install fails out-of-the-box on this host; native code expects GPT-4-class code synthesis and is not provider-agnostic. These are **environment/model-budget limitations plus upstream defects**, not evidence that GPT-4 could not produce a working model; they do mean WorldCoder cannot be adopted as a locally reproducible, provider-independent component without substantial engineering.

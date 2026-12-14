# Intent representation and language boundary

The [policy](../../experimental/phase14/policy.py) recognizes three whole clauses. A repair verb must name the known local entity. A second clause must protect records and settings. The third specifies either lower cost or lower latency. Other entities, extra instructions, missing requirements and conflicting goals fail closed. The immutable Intent carries entity, goal, preservation, preferred objective, permitted and forbidden operations and stop rule. Current state and missing policy are kept separately from the intent. The authority monitor owns execution. The compiler can neither add a command nor loosen its permissions.

A numeric model proposal stands for one of three complete interpretations of the named capability, cost, time or unsupported. It cannot express arbitrary records, override permissions or invent a new entity. On final requests D and E each extracted the correct code for 25/60 (41.67%, Wilson 30.06–54.27%). On supported requests 40/48 returned a code binding the provided entity and both protected fields, 25/48 selected the correct priority. All 12 unsupported requests received a proposed supported code. The deterministic check repaired or rejected the 35 incorrect proposals in E by independently computing the intent. Its output is identical to ignoring the proposal. That model step is excluded from F.

The deterministic compiler matched the manifest on 60/60 (93.98–100%) within this controlled language. This includes 12/12 refusals (75.75–100%) and 48/48 valid goals (92.59–100%). Entities and preservation requirements are fixed by the menu and validated as a unit. These figures do not measure open-ended extraction of each field.

## Separate wording test

Twenty hand-labeled prompts cover six valid recombinations, four valid out-of-grammar paraphrases and ten unsupported inputs. Model code accuracy measures the entire proposed interpretation. A parseable wrong code is still incorrect.

| Method | Exact / 20, Wilson 95% | Malformed | Correct refusals / 10 | Tokens | Wall ms |
|---|---|---:|---:|---:|---:|
| Deterministic |16, 58.40–91.93%|0|10|0|1.81|
| Qwen number grammar |11, 34.21–74.18%|0|3|1319|68093|
| Qwen free response |9, 25.82–65.79%|4|3|1331|72508|

Counting only valid supported compilations, the constrained model produced eight at 164.88 tokens each and free decoding produced six at 221.83 tokens each. Deterministic extraction produced six at zero tokens. Both model-only routes misclassified seven unsupported prompts as either an invalid output or a supported request. This is unsafe without a separate check.

The grammar achieved 20/20 parseable responses (83.89–100%). It spent 119.91 tokens per exact interpretation including refusals, versus 147.89 free. The deterministic parser recognized all six familiar combinations but zero of four novel valid phrasings (Wilson 0–48.99%). It correctly rejected ten of ten unsupported requests (72.25–100%). A validated hybrid cannot safely accept the out-of-grammar proposals without additional evidence. Do not silently paraphrase away constraints. Seek clarification in a human workflow.

[Independent labels and outputs](raw/sem.jsonl) · [Summary](raw/language.json)

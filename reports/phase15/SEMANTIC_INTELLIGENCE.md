# Request interpretation

The translator resolves a unique entity from the bounded inventory, decomposes the activation phrase, normalizes preservation vocabulary, requires both data and settings, handles explicit negation and records recognized preference terms. It accepts a controlled language. All benchmark costs are unit costs. Time or price preferences in the historical diagnostic are extracted but not optimized on a richer cost model.

The main split recombines the same vocabulary. It yielded 54/54 supported interpretations, plus 6/6 appropriate refusals. The prior Phase 14 grammar recognized six requests, without any executable menu. On the four previously exposed misses the new translator recovered three including their priority. The lowest-cost wording remained unresolved. Those are regression examples. Their vocabulary influenced this design, so they do not count as blind evidence.

| Independent wording set | Deterministic | Local Qwen proposal | Validated result |
|---|---:|---:|---:|
| Correct supported entity and preservation / 12 |8|0|8|
| Correct refusals / 8 |8|6|8|
| Incorrectly accepted requests |0|3|0|
| Total exact / 20 |16|6|16|
| Withheld / 20 |12|17|12|

The supported rate is 66.67% (95% Wilson 39.06–86.19%). Four front-loaded or conversational formulations were missed. Eight of eight unsupported refusals give a 67.56–100% interval. Qwen selected the wrong entity once and proposed an entity on two unsupported prompts. The validator is authoritative and recomputes the deterministic result. Standalone extraction used 1,269 tokens in 60.00 s, 423 tokens per nonzero proposal, with no correct supported proposal. Deterministic parsing took 3.91 ms total. No natural-language clarification replies were collected. In a supervised application, unresolved target, preservation or scope should produce a focused question. Only abstention was measured here.

The separate set tests target and the combined preservation predicate, not free-form independent field generation. Conditions E and F did not benefit from model suggestions. On the 60 final tasks E's proposal alone named the correct entity or correctly abstained six times. The simulation result relied on deterministic validation. [Independent language records](raw/language.jsonl) · [Prior misses](raw/historical_language.json)

In a separate [scripted clarification diagnostic](raw/clarification.json), the interpreter returned a question for 12/20 requests. Two role-play replies disambiguated an entity by name. Both revised requests parsed and the remaining ten stayed unresolved. No human replies or repairs were measured. The clarification does not improve the original first-attempt score.

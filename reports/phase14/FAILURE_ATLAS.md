# Earliest observable failures

The [38-row atlas](raw/atlas.jsonl) stores the original request and prompt, initial revision and maximum, three ordered options, model output, all physical simulation probes, final selected index, block or executed result, independent optimum and interventions. The original harness did not elicit an interpretation. The field is null. The user's task was to take the longest legal patch. Options had distinct lengths, so the optimal answer was unique.

| Primary observable category | Count | Evidence |
|---|---:|---|
| F08, selection contradicts a displayed rejection |16|The chosen option was explicitly marked as failing. Execution was blocked.|
| F10, inferior feasible alternative |18|A legal but shorter patch was applied. The displayed set included a longer feasible patch.|
| F09, unused public arithmetic fallback |4|These requests lacked simulator support. The system still deferred to Qwen even though the maximum was explicit.|

The last four also have F15 as a coverage limitation. Three were guard refusals and one an insufficient patch. F09 is a cross-cutting system issue on all failures. F08 is shorthand for an observed contradiction. The experiment cannot identify the internal cause of that choice. No malformed action IDs, missing optimal alternatives, incorrect execution or verifier disagreements were required to explain these failures. A single choice cannot identify hidden intent, memory limitations or fundamental capability. Model choices were restricted to indices one and two despite a valid zero option. No retries were allowed.

The [matrix](raw/interventions.csv) connects IDs to all seven counterfactuals. Task-specific raw prompts and choices are available for review without interpreting internal reasoning.

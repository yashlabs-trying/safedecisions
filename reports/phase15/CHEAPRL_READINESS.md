# Experimental experience boundary

The [54 records](raw/experience.jsonl) can support offline inspection. Join to [sealed trials](raw/final.jsonl) by task and to [effect challenges](raw/effects.jsonl) for discrepancies and corrections. Use [manifest](raw/manifest.json) only for evaluation. Split by structure before any future training. Relabelled copies share an underlying graph.

|Evidence|Permitted interpretation|
|---|---|
|Independently checked minimal completion|Exact unit cost for this goal and graph only|
|Bounded search candidate|Best found under stated limits, no exact value without separate proof|
|Independent observation|Physical readback or grader outcome for executed actions|
|Calibrated prediction|Empirical support conditional on a stable binding|
|Alternative rollout|Unverified hypothesis until replayed|

No scalar reward was assigned. No RL ran. Success-only export omits refusals and most failure diversity. Keep failed trials and counterexamples in evaluation. No evidence yet supports credit assignment, reliable rewards or generalization to independently built applications.

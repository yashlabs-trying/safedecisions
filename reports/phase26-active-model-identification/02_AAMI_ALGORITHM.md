# AAMI Algorithm (Phase26 implemented prototype)
## Pseudocode
```
Input: environment interface E, frozen candidate models H=[h1..hk], interaction budget B
1 canonicalize/deduplicate H by observable behavior signature (single/repeated actions)
2 evidence ← ∅; remaining ← {1..k}
3 loop:
   a for each candidate pair find shortest observable disagreement sequence S via bounded BFS from model initial states
      (sequence length≤6, node≤1600, time≤0.4s; cache per env/pair)
   b if no S: mark bounded-equivalent (not universal equivalence); fallback static prior/simplest or UNKNOWN per policy
   c rank experiments by expected elimination/information per action:
      with two candidates any distinguishing S; prefer shortest reachable sequence; collision variant searches
      two prefixes with same predicted observed endpoint then distinguishing suffix
   d if cost(S)>B or budget exhausted: return UNKNOWN; do not claim truth
   e execute S from a fresh reset of E; charge every action/reset; observe real trace
   f eliminate candidates whose predicted observable trace != real trace
   g if one survives: select it and mark EMPIRICALLY_SUPPORTED within tested scope
     if none survives: return UNKNOWN/REJECTED (all candidates contradicted)
     if several survive: continue
4 evaluate selected model strictly open-loop on independent sealed trajectories
```
## Definitions
- Observable disagreement: candidate traces differ in any of accepted flag, observed state prefix, reward, terminated, invariants at some step; internal hidden state difference alone is not disagreement.
- Reachability: sequences start from environment initial state/reset; all actions executed/charged; adaptive variant stops as soon as one candidate matches actual prefix.
- Selection evidence: predicted-trace match on real executed sequence; candidates not matching are eliminated with contradiction trace preserved.
- Bounded equivalence: no disagreement found within search bound is only bounded evidence, never proof of universal equivalence.
## Implemented mechanisms
Population dedup, pairwise/QBC full-sequence selection, adaptive reachability selection, collision-prefix+suffix search, static/oracle diagnostics, per-env experiment logs/action costs. Rival generation, missing-hypothesis reconstruction, prediction-specific statuses and full semantic validation are **not fully implemented**; see reports08–11. Fresh benchmark uses same selection over frozen Phase25 D candidate populations; no end-to-end new discovery loop was built.

# Test I — RL Experience Admission

## Interface

Every experience includes initial state, action, before/next state, reward, terminal,
rule versions, evidence provenance, validation scope, uncertainty status and admission
decision. Three classes:
1. Independently observed experiences.
2. Qualified simulated experiences within explicit validated scope.
3. Uncertain, stale or contradicted experiences — never silently admitted.

Implemented in `phase17/rl.py`: reward/terminal type and independent verifier checks,
duplicate detection, quarantine, provenance, dependency-based invalidation, and
reward-hacking tests. No neural weights were trained.

## Measured corpus

- Total candidate records generated: 1080; unique stored experiences: 772 (admission duplicate rejections: 392).
- Class counts: observed=60, qualified simulated=561, uncertain/quarantined=151.
- Admitted trusted experiences: **621**; quarantined unique: 151; diversity of trusted state-actions: 98.9%.
- Throughput: ~18.9 qualified experiences/sec on this host (includes generation/validation overhead).
- Independent stratified re-verification of admitted simulated sample: 90 checked; state ok 90, reward ok 90, terminal ok 90; wrong transitions 0, wrong rewards 0, wrong terminals 0, false completions 0.

## Contamination and reward hacking

- Contamination candidates (corrupted validated-looking model with truly wrong predictions + unvalidated models): **78/78 rejected/quarantined; 0 admitted**.
- Reproduced original reward-hacking failures: **3/3 rejected** (distributed cooldown, software configuration omission, filesystem read-only permission).
- Novel exploits (incomplete constraint, misleading reward, invalid terminal): **3/3 rejected**.
- Invalidation propagation after disproving one rule per family: dependent experiences were reclassified/quarantined (see `evidence/experience_admission_records.json`); unaffected knowledge preserved.
- Deletion/invalidation does **not** claim to reverse neural weight updates.

## Verdict

Conditional GO as a data-admission gate. It is only as trustworthy as the independent
reward/terminal verifier supplied by the caller and the validated model scope. Corpus
diversity is synthetic; no neural-learning readiness claim.

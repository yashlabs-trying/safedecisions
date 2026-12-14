# False assurance in the warehouse

The original rule selected stock < 5 with a decrement of held. The fixture permits decrement when held is at least two or VIP is set, subject to nonnegative inventory. In order (stock, held, VIP), the independent replay produced these discrepancies.

| Input | Certified | Observed |
|---|---|---|
| (5,2,1) |reject|(5,1,1)|
| (1,1,0) |(1,0,0)|reject|
| (5,1,1) |reject|(5,0,1)|

The original hypothesis space excluded the disjunction. All surviving candidates fit the observed subset. Two successful challenges could agree with the same spurious stock threshold. Promotion generalized that agreement to unobserved inputs. The necessary variables were present, the decrement was right, and the acquisition and holdout sets were disjoint. No evidence implicated stale data, a hidden variable, a state collision or label leakage. Model misspecification and the promotion policy together explain the failure. Restoring the model repeated the error.

Phase 12's repair admits a bounded disjunction after exhaustion. The new revision adapter makes verification independent of the inference path. A forecast from a singleton family stays inferred even after convergence. A missing observation with no budget yields UNKNOWN. Tests repeat the warehouse cases and three separate exclusion holes with misleading consensus. This rules out promotion by consensus in the tested interface, subject to honest snapshot identity and trusted observations. A silent external change defeats those assumptions. No general safety theorem follows.

See [permanent tests](../../experimental/phase13/checks.py), [original results](raw/historical.json) and [discrepancy timeline](raw/ledger.json).

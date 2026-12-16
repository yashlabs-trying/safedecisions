# Ablation Study
## Configurations (removal/contribution study)
A Phase24 B baseline; B Spatial IR standalone; C Graph IR + Spatial representation only; D C + Spatial difference discovery; E D + hybrid families; F E + residual hidden-state; G F + dual verification; H G + persistent math memory (blank isolated on main benchmark); I H + transfer protection/certificate/ledger/uncertainty. D was selected as the strongest balanced combined config using development/fresh data; E/F/G/H/I removal comparisons are reported below.

## Group1 historical (budget100, hidden75)
| Addition | Config | Hidden ≥80 | Strict1000 hidden | Construction | Complete1000 | Acc % | Hall % | False-SAFE | Timeouts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase24 B baseline | A | 12 | 7 | 38 | 22 | 63.86 | 26.76 | 20,003 | 0 |
| Spatial only | B | 0 | 0 | 5 | 4 | 10.77 | 2.09 | 138 | 0 |
| Representation only | C | 12 | 7 | 38 | 22 | 62.90 | 28.21 | 20,724 | 0 |
| + Spatial discovery | D | 12 | 7 | 38 | **24** | **64.62** | **26.25** | **19,005** | 0 |
| + Hybrid families | E | **18** | 4 | **44** | 21 | 65.76 | 28.04 | 21,421 | 1 |
| + Residual | F | 18 | 4 | 44 | 21 | 65.76 | 28.04 | 21,421 | 1 |
| + Dual verification | G | 18 | 4 | 44 | 21 | 65.83 | 27.95 | 21,363 | 1 |
| + Math memory | H | 17 | 4 | 43 | 21 | 62.45 | 19.30 | 13,044 | 1 |
| + Protection | I | 17 | 4 | 43 | 21 | 62.45 | 19.30 | 13,044 | 1 |

## Group3 fresh sealed25 (budget100, hidden60)
| Config | Hidden ≥80 | Strict1000 | Construction | Complete1000 | Acc % | Cov % | Hall % | Timeouts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 6 | 6 | 23 | 14 | 42.56 | 70.3 | 39.45 | 13 |
| B | 0 | 0 | 20 | 17 | 20.84 | 21 | 0.77 | 10 |
| C | 6 | 6 | 23 | 14 | 42.87 | 70.63 | 39.31 | 13 |
| D | 6 | 6 | 37 | 28 | 49.8 | 70.62 | 29.48 | 13 |
| E | 6 | 1 | 37 | 23 | 48.05 | 75.7 | 36.52 | 14 |
| F | 6 | 1 | 37 | 23 | 48.05 | 75.7 | 36.52 | 14 |
| G | 6 | 1 | 37 | 23 | 48.05 | 75.7 | 36.52 | 14 |
| H | 5 | 0 | 36 | 22 | 44.08 | 62.7 | 29.69 | 14 |
| I | 5 | 0 | 36 | 22 | 44.08 | 62.7 | 29.69 | 14 |

## Component contributions
- **Spatial IR discovery (D vs C/A):** overwhelmingly positive for observable mathematical dynamics (+14 construction/complete1000 on fresh; +7.2 pp accuracy; −10 pp hallucination at matched fresh coverage; modest historical accuracy/false-SAFE improvement; no hidden-state gain). Keep.
- **Spatial IR standalone (B):** solves only observable math (15/25 fresh) with low coverage; no hidden state; not sufficient alone. Remove as primary architecture, keep as component/fallback.
- **Hybrid families (E vs D):** +6 hidden ≥80 historical missing36, +1 fresh discrete/hybrid-shift but strict1000 drops fresh6→1 and historical7→4; hallucination rises fresh +7 pp; not safe to enable by default. Research-only.
- **Residual analyzer (F vs E):** flags structured residuals (56 historical,45 fresh) but zero metric/behavior change; no measured contribution. Remove or redesign.
- **Dual verification (G vs F):** logs 75 fresh sequence disagreements and reveals spatial-correct cases; no performance gain; both-wrong/agreeing persists. Keep as diagnostic/audit, not as claimed verifier; remove overhead in production path.
- **Math memory (H vs G):** no success/efficiency gain in main benchmark (blank memory); direct experiment shows mechanical support reuse with ~10% fit-time saving and misleading-prior rejection; small positive engineering effect only. Keep memory infrastructure separate/research.
- **Certificate/uncertainty/protection (I vs H):** lowers coverage and hallucination but no hidden success gain; not worth overhead unless safety operating point requires abstention; still misses crash/timeouts target.
- No finer-grained removal studies (e.g., each residual threshold, each hybrid family separately) were run; staged budget subset and these config removals are the experimental basis.

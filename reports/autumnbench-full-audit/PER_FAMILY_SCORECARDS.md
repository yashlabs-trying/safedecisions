# Per-family scorecards (public 60 tasks; 20 worlds x 3 families)

| Family | n | Full credit | Partial | Submitted zero | Submitted negative | UNKNOWN no submission | Official scored | Submitted | Raw points | Raw mean | Clipped mean | Equal-weight comparison note |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| change_detection | 20 | 0 | 0 | 0 | 20 | 0 | 20 | 20 | -20.0 | -100.0% | 0.0% | Opus4.6 published: CD19.8%, MFP44.2%, Planning55.8% (full129) |
| masked_frame_prediction | 20 | 0 | 0 | 0 | 1 | 19 | 1 | 1 | -1.0 | -5.0% | 0.0% | Opus4.6 published: CD19.8%, MFP44.2%, Planning55.8% (full129) |
| planning | 20 | 0 | 0 | 20 | 0 | 0 | 20 | 20 | 0 | 0.0% | 0.0% | Opus4.6 published: CD19.8%, MFP44.2%, Planning55.8% (full129) |

**Outcome category totals across public60:** {"unknown_no_submission": 19, "submitted_zero": 20, "submitted_negative": 21}

**Full 129 suite:** 69 tasks unavailable in official public manifest_public.json (total_count60); other manifests return HTTP403. Full-suite raw points denominator unavailable; public60 denominator used. If missing69 were zero-earned, public points remain -21 raw (0 clipped) but full target64.5 points cannot be verified.

**All-task operational score:** unanswered UNKNOWN tasks receive0; raw rewarded answers retained (21 negative submissions) = -21/60 = -35.0%; nonnegative-clipped operational =0/60=0.0%. Conditional mean over41 officially scored submissions = -51.22%; do not interpret as full benchmark score.

**Exposed-pilot sensitivity:** 2ARJ7 UNKNOWN unscored; other59 raw -21/59=-35.59%, submitted41/scored41, clipped0%.

**50% target:** public60 target30 points; raw miss by51 points (earned-21); clipped miss by30 points; full129 target64.5 points undetermined due69 unavailable.

**Published Opus 4.6 reference:** family means CD19.8, MFP44.2, Planning55.8; equal-weight mean=(19.8+44.2+55.8)/3=39.933→39.9%. Our public equal-weight family mean raw=(-5+0-100)/3=-35.0%, clipped0.0%. Inputs differ (public20 worlds/60 vs full43/129, non-LLM automatic vs Opus, no scratchpad, planning/CD capability gaps); Opus per-world public-subset scores are not available, so only published full-suite family means can be compared.

# Phase 38 transition comparison table

## Exploration transitions (frozen learner fit checks these 10 evidence transitions; table is reconstructed diagnostic ordering)

| Frame/evidence | Public world action | Comparable visible cells | Candidates entering | Candidates surviving | Reason for elimination |
|---|---|---:|---:|---:|---|
| exp 1 (step 1) | `left` | 256 | 256 | 0 | all candidates move red/static object incorrectly |
| exp 2 (step 2) | `right` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 3 (step 3) | `up` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 4 (step 4) | `down` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 5 (step 5) | `click 7 3` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 6 (step 6) | `click 2 8` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 7 (step 7) | `left` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 8 (step 8) | `right` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 9 (step 9) | `up` | 256 | 0 | 0 | no candidates left from evidence index0 |
| exp 10 (step 10) | `down` | 256 | 0 | 0 | no candidates left from evidence index0 |

## MFP test frames (frozen learner checked only final unmasked cells; had zero candidates before this check; frame-by-frame values are diagnostic)

| MFP frame | video_location | Public transition action | Agent playback action | Comparable visible cells | Masked cells | Frozen candidates entering/surviving | Diagnostic selective rule visible match | One-step from observed prev |
|---:|---|---|---|---:|---:|---|---|---|
| 0 | `0/11` | `start` | go-to-test/initial | 256 | 0 | 0 / 0 | start | — |
| 1 | `1/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 2 | `2/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 3 | `3/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 4 | `4/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 5 | `5/11` | `right` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 6 | `6/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 7 | `7/11` | `noop` | step | 256 | 0 | 0 / 0 | MATCH | True |
| 8 | `8/11` | `noop` | step | 244 | 12 | 0 / 0 | MATCH | True |
| 9 | `9/11` | `up` | step | 244 | 12 | 0 / 0 | MATCH | None |
| 10 | `10/11` | `noop` | step | 244 | 12 | 0 / 0 | MATCH | None |
| 11 | `11/11` | `noop` | step | 244 | 12 | 0 / 0 | MATCH | None |

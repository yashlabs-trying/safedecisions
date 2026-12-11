# DeepSeek API Configuration — BLOCKED

## Status

**BLOCKED: authentication failed.** No DeepSeek inference was run. No API tokens were
consumed. No comparative results were produced or fabricated.

## Requested configuration (from the task)

| Item | Value |
|---|---|
| Endpoint | `https://api.deepseek.com` |
| Model | `deepseek-v4-pro` |
| Thinking | enabled |
| Key source | `DEEPSEEK_API_KEY` |

## What was verified

* `GET https://api.deepseek.com/models` with the supplied key returned
  **HTTP 401 Unauthorized**.
* No `DEEPSEEK_API_KEY` exists in the user/machine environment; no alternative
  credential is configured.
* The supplied credential has an `oc_sk_...` format, which is **not** the DeepSeek
  key format (`sk-...`). It may belong to a different provider/gateway.
* The local secret file created for the attempt was deleted. No credential is stored
  in the repository, reports, or Git.
* The exposed credential should be **revoked/rotated**, because it was shared in
  plaintext and may be valid elsewhere even though DeepSeek rejects it.

Official docs were checked: `deepseek-v4-pro` exists and supports thinking, tool calls,
and a 1M-token context. Current listed pricing is $0.66/M input (cache miss, off-peak),
$1.32/M peak, and $1.98/M output off-peak / $3.96/M peak. The $5 budget is plausible
for a subset, but cannot be used without valid credentials.

## Baseline preserved

| Item | Value |
|---|---|
| Branch | `eval/deepseek-real-world` |
| Base commit | `234bf71` |
| Rust tests | 36 passing |
| Engine binary | `/home/yashs/sd-target/release/safedecisions` |
| Source/reports | preserved |
| Core changes | none |

## What is needed to continue

Provide one of:

1. A valid DeepSeek API key (`sk-...`) for `https://api.deepseek.com` and model
   `deepseek-v4-pro`; set it as `DEEPSEEK_API_KEY` (do not paste it into the repo), or
2. Explicit authorization to use the **OpenCode** endpoint/model that matches the
   supplied `oc_sk_...` credential, including the exact base URL and model ID.

Do not silently substitute a model, endpoint, or provider. Once unblocked, the planned
next steps are: small calibration call → freeze reasoning configuration → freeze 20
tasks → run A/B/C/D/E + F/G → independent native verification → economics + reports.

No external push or release was performed.

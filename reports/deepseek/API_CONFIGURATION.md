# DeepSeek API Configuration — BLOCKED

## Status

**BLOCKED: no working inference credential.** No model-generated task run was
performed. No API tokens were consumed. No comparative results were produced or
fabricated.

## Attempt 1 (first supplied key)

* `https://api.deepseek.com/models` → **HTTP 401**.
* Key format was `oc_sk_...`, not a DeepSeek `sk-...` key.

## Attempt 2 (second supplied key, `sk-live-...`)

| Endpoint | Header | Result |
|---|---|---|
| `https://api.deepseek.com/models` | `Authorization: Bearer` | **401** |
| `https://api.deepseek.com/chat/completions` | `Authorization: Bearer` | **401** |
| `https://opencode.ai/zen/go/v1/models` | `x-api-key` | 200 (public catalog) |
| `https://opencode.ai/zen/go/v1/chat/completions` | `x-api-key` + `x-opencode-session` | **401 Invalid credential** |
| `https://opencode.ai/zen/go/v1/chat/completions` | `Authorization: Bearer` + session | **401 Invalid credential** |

The OpenCode Go model list includes `deepseek-v4.1-flash` and `deepseek-v4-pro`, and
the documented base URL `https://opencode.ai/zen/go/v1` is reachable, but the supplied
key is rejected for inference. The model list appears to be served without a valid
inference credential, so its 200 response is not evidence that the key works.

No 400/401 attempt generated billable tokens. The key was deleted from the local secret
file. No credential is stored in the repository, reports, or Git.

**Both keys were shared in plaintext and must be revoked/rotated**, even though
inference was rejected.

## Requested/available configuration

| Item | Value |
|---|---|
| DeepSeek direct endpoint | `https://api.deepseek.com` |
| DeepSeek model | `deepseek-v4-pro` (task originally requested) |
| User-selected model | `deepseek-flash` / OpenCode `deepseek-v4.1-flash` |
| OpenCode Go base | `https://opencode.ai/zen/go/v1` (docs) |
| Thinking/tool calls | Supported by these models per docs |

Official DeepSeek pricing checked: `deepseek-v4-pro` $0.66/$1.98 per 1M off-peak;
OpenCode Go `deepseek-v4.1-flash` $0.15/$0.60 per 1M. A $5 budget is plausible once
inference works.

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

Provide a credential that actually authorizes chat completion, plus the exact working
base URL/model/header combination. Minimum verification (must return 200 and a
completion, not 401):

```bash
curl -sS https://api.deepseek.com/chat/completions \
  -H "Authorization: Bearer $DEEPSEEK_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-v4-pro","messages":[{"role":"user","content":"Reply OK"}]}'
```

or the equivalent OpenCode Go call with a key from the OpenCode Go console. Do not
silently substitute a provider/model. Once unblocked, the frozen plan is: calibration →
freeze reasoning configuration → freeze 20 tasks → A/B/C/D/E + F/G → native
verification → economics + reports.

No external push or release was performed.


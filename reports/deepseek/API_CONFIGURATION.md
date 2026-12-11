# API Configuration — DeepSeek Flash via OpenCode Go

## Verified working configuration

| Item | Value |
|---|---|
| Base URL | `https://opencode.ai/inference/go/openai/v1` |
| Chat endpoint | `/chat/completions` |
| Model | `deepseek-v4.1-flash` |
| Auth | `Authorization: Bearer <OPENCODE_API_KEY>` |
| Required routing header | `x-opencode-session: <unique session id>` |
| User-Agent | `simulation-engine-eval/1.0` |
| Thinking mode | enabled by default; response includes `reasoning_content` |

## Preflight evidence

* `GET https://opencode.ai/inference/go/v1/usage` → **HTTP 200**.
  `rolling=1%`, `weekly=63%`, `monthly=66%`; Go entitlement confirmed.
* `POST /chat/completions` with `deepseek-v4.1-flash` → **HTTP 200**.
  Response model `deepseek-v4.1-flash`; content `OK`; usage
  `prompt_tokens=32, completion_tokens=18, reasoning_tokens=15`, billed through Go
  allowance (`cost=0`, `billing_source=go`).
* A public `/models` request was **not** treated as authentication evidence.

The local secret file was deleted after the runs. No credential appears in this
repository, reports, or Git.

## Pricing (for accounting)

OpenCode Go lists DeepSeek V4.1 Flash at **$0.15 / $0.60 per 1M input/output tokens**.
The provider reports `list_cost` per call and an allowance. Cash expenditure for these
runs was **$0** under the Go allowance; list-equivalent usage is recorded in
`reports/deepseek/raw/deepseek_agent.json`.

## Scope note

The user requested `deepseek-flash`; the served OpenCode model ID is
`deepseek-v4.1-flash`. No model substitution occurred beyond using the requested Flash
family through the authorized OpenCode Go endpoint.

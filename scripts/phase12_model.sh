#!/usr/bin/env bash
set -euo pipefail
T="$PWD/target/p12"
P="$PWD/reports/phase12/raw"
echo "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b  target/p12/runtime.tgz" | sha256sum -c
echo "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e  target/p12/qwen.gguf" | sha256sum -c
D=$(mktemp -d)
tar xzf "$T/runtime.tgz" -C "$D"
export SD_PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
"$D/llama-b13171/llama-server" -m "$T/qwen.gguf" --host 127.0.0.1 --port "$SD_PORT" -ngl 0 -t 4 -c 2048 -np 1 --no-webui >"$T/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..180}; do
  kill -0 "$pid"
  if curl -fs "http://127.0.0.1:$SD_PORT/health" >/dev/null; then break; fi
  sleep 1
done
cd experimental/phase12
if [[ $1 == rules ]]; then
  python3 -c 'from fixtures import *;[print(json.dumps(public(i))) for i in range(24)]' >"$P/public.jsonl"
  timeout 3600 python3 local_model.py <"$P/public.jsonl" >"$P/priors.jsonl"
else
  timeout 3600 python3 agent.py
fi

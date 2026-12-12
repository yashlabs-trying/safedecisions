# Mini-SWE comparison eligibility

**BLOCKED.** The local Mini-SWE checkout at
04d809ceab9df28f9adaed044884180159172930 contained its package manifest.
Python 3.14.4 could locate minisweagent. The Windows and WSL environment checks
did not find DEEPSEEK_API_KEY. No other authorized model endpoint was supplied.
The follow-up preflight is captured in ../phase8b/raw/model_preflight.json.

To reproduce without logging secrets, use `git -C /path/to/mini-swe-agent rev-parse HEAD`
and `python3 -c 'import os,importlib.util as u;print(u.find_spec("minisweagent") is not None,bool(os.getenv("DEEPSEEK_API_KEY")))' `.

No request was sent. There is no latency, token, cost or quality result for
DeepSeek V4.1 Flash. The historical smaller-model and prior provider experiments
do not meet the matched-agent protocol. The structured fixture tests are separate.
No claim of advantage over Mini-SWE is supported.

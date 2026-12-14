# Reliability boundary

The supported interface is Session.query with a trusted, bounded adapter. Internal mutation methods, Python objects, filesystem access and the observer callback are trusted code. The finite table is not an untrusted plug-in boundary. The agent gets a three-item menu. No generated text can run as a command. Fixture processes use constant executables, fixed arguments, isolated directories, local sockets, a restricted Git environment and timeouts.

| Risk | Finding |
|---|---|
| Wrong dependency, episode, environment or semantics | Mismatched Scope returned UNKNOWN. Dropping an unrelated tag preserved a confirmed result. |
| Hash collision | Distinct integer fingerprints 0 and 2^61−1 collide in CPython and remained distinct dictionary keys. |
| Order and shared state | Revision 5→6 followed by rejection stops at 6. An insufficient budget cannot establish the second step. |
| Concurrent change | A changed token during readback invalidates the session. A final check handles a detected change before return. There is no transactional lock spanning external execution. |
| Silent effects or poisoned data | A well-formed false observation or reused token can produce a stale VERIFIED result. The negative control deliberately demonstrates this. Contradictory forced readback and malformed payloads fail closed. Ordinary hits do not poll for contradictions. |
| Exhaustion and cancellation | Bounded length, revision, candidates, evidence and callbacks. Cancellation is cooperative between calls. An unresponsive observer can still block. No aggregate process-tree enforcement. |
| Isolation | Sessions own their tables. Independent temporary directories are used for physical replay. No certification for undeclared shared or irreversible effects. |

[Seven tests](raw/checks.txt) include the deliberately failing assumption described above. They check examples, not probabilistic guarantees. The [sustained run](raw/sustain.json) covered 20 blocks of 50,000 three-step requests, 15 observations and 2,999,985 hits. The process peak was 27,464 KiB in the first and last block. First and last latency was 21.74 and 17.00 µs/request. Entries stayed at 15. Repeating 13 starts one million times is a bounded memory check. It provides no million-sample reliability guarantee. At most 128 records are admitted per session. The host must bound the number of concurrent sessions.

The Phase 11 source and dependency manifests are unchanged. Hard aggregate process limits, trustworthy dependency discovery, authenticated observations, transaction isolation and independent safety authorization remain open. No autonomous deployment.

# Deployment decision

**NO GO for an enterprise pilot. CONDITIONAL GO for isolated local review.** Use only the five fixed examples, a trusted single operator, trusted build and environment, loopback, a private temporary workspace, no secrets, no external business data and one request at a time. Use API_CONTRACT.md. Do not point the worker at a real repository, service or database. Reject unsupported operations and inspect failures. Do not retry arbitrary partial writes using stale evidence.

The local candidate is the WSL executable and staged scripts under target/p9/install. Generated binaries remain ignored. Build instructions, hashes and SBOM are committed. No Windows build, hosted endpoint, model access or external release was authorized or tested here.

Blocking evidence gaps include noncooperative writers, host crash recovery, enforceable aggregate CPU, memory and storage quotas, direct native paths outside the worker, broader executable advisories, a long soak, consistent end-to-end speed and matched agent economics. The supported worker provides no authorization for general real infrastructure. See FINAL_VERDICT.md for gate dispositions.

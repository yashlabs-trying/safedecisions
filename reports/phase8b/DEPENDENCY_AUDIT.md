# Dependencies and notices

Run `python3 scripts/phase8b_dependencies.py` after the offline Cargo audit.
raw/cargo-sbom.json records eleven locked third-party packages, versions,
checksums, dependency edges, crate descriptions, direct status, licenses and
build targets. raw/dependencies.json records local tool versions, the optional
solver distribution graph and deduplicated Cargo license texts.

| Component | Purpose and decision |
|---|---|
| serde 1.0.230 and serde_json 1.0.157 | Direct, typed IR and JSON. Removing them requires replacement parsing and serialization. |
| serde_core and serde_derive 1.0.230 | Trait implementations and generated serialization. Derive is build-time. |
| syn 3.0.10, proc-macro2 1.0.107, quote 1.0.47, unicode-ident 1.0.27 | Macro parsing and token emission. No independent runtime service. |
| memchr 2.8.4, itoa 1.0.19, zmij 1.0.23 | JSON scanning and numeric formatting. Transitive. |
| OR-Tools 9.15.6755 | Optional Python solver and benchmark. Nine installed graph nodes including OR-Tools, captured in raw/dependencies.json. |
| Fast Downward 00e36209479b0159b3880ac9d73a19fcd57883e5 | External benchmark checkout. Neither bundled nor needed for native planning. |
| Git 2.53.0, Python 3.14.4, SQLite 3.46.1 | Local qualification fixtures. Python packaging is also used to inspect installed distributions. |
| Mini-SWE 04d809ceab9df28f9adaed044884180159172930 | Local checkout only. No authorized model comparison. |

Cargo tree reported no duplicate versions. Build and test used locked offline
resolution. The repository MIT license and dependency notices are preserved.
No optional binary is redistributed. cargo-audit, cargo-deny and pip-audit were
absent. No live advisory scan, maintenance-status assessment or complete SBOM
for dormant historical model environments was completed. No inference about
absence of known vulnerabilities follows from resolution or passing tests.

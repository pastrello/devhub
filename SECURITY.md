# Security

Laboratory only. No production access, privileged execution, automatic shell execution, cloud fallback, credential handling or account creation. Use trusted endpoints on private networks; prefer HTTPS. HTTP redirects and ambient proxies are refused. Do not use confidential prompts as CLI arguments. Local model tags are not proof of local execution: verify actual backend, model licensing, integrity, and no cloud routing. Restrict access to the state directory. Never publish secrets in this public repository. No claim of complete sandboxing or zero indirect electricity/network costs. Report security issues privately to the maintainer; do not post secrets in public issues.


## Discovery endpoint policy (0.1.2)

Model discovery is opt-in for each `models online` request. Search terms go to Hugging Face's public API; avoid submitting secrets, internal repositories or customer names. Results are untrusted metadata and never become executable commands or automatically approved downloads. GitHub releases are informational only, not update approval. Only fixed official HTTPS origins and API paths are queried; redirects and ambient proxies are disabled, response bytes capped, and no keys or browser account tokens are used. Persistent SQLite snapshots are private to the DevHub runtime user. Model fit calculations are heuristic and cannot certify LXC driver compatibility or security. Do not enable cloud inference or expose unauthenticated Ollama API publicly.


## Model preflight and supply chain (0.1.3)

An official registry manifest is not equivalent to a signed license, a vetted model, a trustworthy quantization or a guaranteed fit. Public tags can be retargeted. Every automated installation requires a stored preflight less than one hour old, unchanged manifest fingerprint, enough estimated disk space and explicit flags confirming download, license review and locally trusted inference. Off-host installation through unauthenticated Ollama API is blocked in the new command. The legacy curated-only pull remains for compatibility; use the reviewed preflight path for new models. Future hardened implementation should bind model digest to actual installed artifact and check original model card/license and runner compatibility. Do not grant broad permissions to Ollama's model directories to satisfy a non-root DevHub installer.


## 0.1.4 local worker and benchmark

Only local Ollama (localhost/127.0.0.1/::1) is accepted for automated benchmarks, with explicit `--trust-local-endpoint` approval. The wizard requires an interactive terminal; guided preflight does not download anything and performance probes require explicit confirmation. Benchmark prompts are fixed and not customer data, but generated content/telemetry is saved in the per-user SQLite registry. This is not a production multiagent sandbox. Remote worker registration, exposed ports, identity management and cloud execution are intentionally absent.


## 0.1.5 worker inventory trust model

Imported snapshots are not authenticated, are limited to descriptive metadata and **must never be interpreted as authorization for control-plane access or execution**. Input fields, ID syntax, file size, GPU values and model tags are validated with a strict whitelist. File import rejects symbolic links. `--confirm-import`, `--confirm-enroll` and `--confirm-forget` are required for changes; replacement also requires `--replace`. The 15-minute age limit only indicates how old a snapshot is, **not a verified remote heartbeat**. Public IPs, keys, shell commands, passwords and endpoints are not part of the schema. Future worker agents must be independently authenticated and audited.


## Worker mTLS policy — design not deployed

A [ADR-0001](docs/adr/0001-worker-mtls.md) specifies TLS 1.3 + mutual CA-based certificate validation + exact DNS SAN binding (`ia-01.worker.devhub.internal`) + per-worker SHA256 certificate fingerprint allowlisting. Merely importing worker metadata never authorizes a connection. The experimental `worker_mtls.py` accepts only read-only inventory/health actions after post-handshake identity validation; no listener, enrollment network service, runtime certificate generation, privileged integration or remote inference is included. Private keys must be operator provisioned and protected (file permissions `0600` or stricter); never place a CA key or worker private key in Git, audit logs or user chat. Certificate verification/PKI issuance and real handshake negative tests remain required before any remote deployment.


## TLS 1.3 loopback integration validation (experimental)

Real handshake negative/positive integration tests run on `127.0.0.1` only, binding port 0, with one-day disposable certificates created by local OpenSSL in a private temporary directory. Keys are set to 0600, and test CA files must never be reused for production. The Core-side mTLS server verifies client cert chain + clientAuth EKU and binds DNS SAN and pinned DER SHA256 to an explicit worker ID. The client verifies Core server's chain, serverAuth EKU and DNS hostname. Tests prove rejection for absent client certificate, unknown client/server CA, wrong worker SAN, wrong server name, unapproved pin and TLS 1.2-only client. They do **not** prove hardening of a future network daemon, full certificate rotation/revocation, correct access controls across machines, response message framing or secure session lifecycle. The test-only server sends a two-byte `OK` after authenticated authorization; no inventory is transmitted and no remote tasks are possible.


## Task Manager 0.1.7-lab: no generated-code execution

Phase-1 Task Manager accepts only a pinned versioned test profile and an explicitly approved locally installed Ollama model on HTTP loopback. It does **not** run, import, evaluate with `eval`/`exec`, compile to bytecode, run a shell or save generated Python to a repository. `ast.parse` is used solely for bounded syntactic screening (16KiB output / 600 AST nodes); no semantic guarantees. The only positive acceptance state is `static_passed_review_required`: independent sandbox testing and human approval remain mandatory.

File import requires an absolute regular file (no final symlinks, max 32KiB); imported response JSON is marked `operator_imported_unverified` and never treated as authenticated provider output. A task is immutable after creation and has at most five evaluation attempts. Each generated response, hash and assessment remains in private SQLite; do not pass secrets to task prompts, model output or logs. No cloud inference, arbitrary commands, repository changes, remote workers or service listeners. An authenticated network transport and an isolated executor are separate future threat models.


## 0.1.8-lab — untrusted code functional testing threat model

This is a Linux bubblewrap-only experiment, **NOT a production hardened sandbox**. The entry point `tasks verify` requires `--confirm-untrusted-execution` and a registered Task #001 response. It refuses root, absent `bwrap`, setuid `bwrap`, a Python interpreter outside `/usr`, absent trusted oracle and source larger than 16KiB/600 AST nodes. No host subprocess fallback or auto-install exists.

The sandbox runs with new user/net/pid/ipc/uts namespaces, no host network or GPU mount, read-only system interpreter and /work, empty default root, minimal /dev and /proc from the PID namespace, empty /tmp and a cleared environment. It applies wall time, CPU, address-space, file size, file descriptor and process limits. The trusted harness performs independent worker ID cases, not tests authored by the model.

Failure to create namespaces (common in restricted Proxmox LXCs) is **not** a reason to disable unprivileged namespace restrictions, switch to privileged LXC, enable setuid bubblewrap or execute arbitrary generated code as root. If the isolation preconditions fail, stop. The parent does not mount secrets, credentials or project repositories, but kernel bugs or errors in bubblewrap still matter. The host stores only bounded reports and the original response in a private SQLite file. Even a passing functional report requires separate human review, policy approval, security audit and future deployment controls before generated code can affect projects.

No permanent daemon, LXC provisioning, external port, cloud provider or model download is introduced by this branch. The operational installers explicitly refuse installation of this experimental release.


## 0.1.9-lab — isolation smoke tests and oracle integrity limitation

The `sandbox-check` command is an operator-approved, benign test that runs a **trusted** static Python probe inside the same Bubblewrap policy as `tasks verify`, never generated/model output. Host-side control creates a non-secret private sentinel file and a TCP listener on `127.0.0.1`; the child checks that the host file and host loopback service are inaccessible, as well as excluded host paths/GPU, PID namespace, UID, zero effective capabilities, resource limits, environment, and CWD. No actual secrets are opened, and neither firewall nor sysctl is changed. A successful 13-check report is a **limited smoke-test observation**, not proof of containment against exploits.

**Outstanding integrity concern:** the v0.1.8 functional oracle imports generated Python into the **same interpreter** that computes and prints the oracle's result. A deliberately hostile candidate could interfere with Python globals/modules/stdout or forge the final report. Consequently, do not treat `functional_status: passed` as cryptographically authentic or production-grade validation for arbitrary untrusted models. Never auto-merge or execute arbitrary generated code on the strength of this status; separate evaluator and candidate in distinct processes and use an independent trusted parent to decide test outcomes in a future revision. The positive reference fixture in v0.1.9 is authored/reviewed test code, not a model output. Keep both PRs draft until this architecture and hostile-code testing are addressed.


### Strict PWD handling for the sandbox (experimental 0.1.9)

In the IA-01 smoke test, the only extra environment key was `PWD`. Rather than allow arbitrary `PWD`, the sandbox invocation now sets `PWD=/work` explicitly after `--clearenv`. The trusted child checks the exact key/value dictionary: `HOME=/nonexistent`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE=1`, and `PWD=/work`. Unexpected or missing keys **or wrong values** fail the `clean_environment` check. Only variable names appear in bounded diagnostic reports. This change is not a sandbox escape test and does not remove the unresolved interpreter-sharing risk.

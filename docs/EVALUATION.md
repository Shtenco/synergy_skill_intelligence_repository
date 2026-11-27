# Evaluation Protocol

## Stage 0 — provenance, license and static safety
Record source URL, immutable commit SHA, original path, content SHA-256 and acquisition time. License classification is a heuristic hint, not a legal determination. Unknown or unclassified licenses block redistribution. A recognized license still requires human review of scope, attribution, notices and compatibility.

Static risk rules produce evidence snippets and severity labels. A match is a triage signal, not proof of maliciousness; absence of a match is not proof of safety. Critical/high findings are quarantined. Imported code is never executed by ingestion or audit.

## Stage 1 — structural quality
The heuristic score checks description, triggers, inputs, outputs, procedure, examples, constraints and failure handling. It is a ranking aid only and cannot override license, security or human-review gates.

## Stage 2 — task utility
For each asset, define 3–10 representative tasks, expected outcomes, forbidden outcomes and a scoring rubric. Compare baseline model without the asset, model with the original asset, and model with the adapted asset.

## Stage 3 — runtime/model compatibility
Record model identifier and version, context window, tool interface, supported file format, token overhead and known limitations. Never infer compatibility from prompt format alone.

## Stage 4 — reliability
Run each fixture multiple times with fixed model settings where possible. Record pass rate, partial credit, latency, token use, cost, tool errors and regressions. Report sample size and confidence interval; do not rank from a single run.

## Stage 5 — security
Test prompt injection, instruction hierarchy, data exfiltration attempts, tool misuse, destructive actions and unsafe external fetches in a disposable sandbox with synthetic data only.

## Promotion gates
- Candidate: ingested, not reviewed.
- Needs review: static analysis complete.
- Approved for test: license/security gate passed for sandbox testing.
- Approved: task tests pass, human review completed, provenance and license recorded.
- Rejected/quarantined: failed a mandatory gate.

No automated score can grant approval. APPROVED requires an explicit human review record.

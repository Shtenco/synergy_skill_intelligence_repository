# Evaluation Protocol

## Stage 0 — static eligibility
Verify source identity, license evidence, provenance, encoding, content size and security triage. Unknown license means no redistribution. Any critical risk flag means QUARANTINED pending review.

## Stage 1 — structural quality
Measure metadata completeness, clear triggers, required inputs, expected outputs, ordered procedure, constraints, examples, failure handling and referenced resources.

## Stage 2 — task utility
For each asset, define 3–10 representative tasks, expected outcomes, forbidden outcomes and a scoring rubric. Compare:
- baseline model without the asset;
- model with the original asset;
- model with the adapted asset.

## Stage 3 — runtime/model compatibility
Record model identifier and version, context window, tool interface, supported file format, token overhead and known limitations. Never infer compatibility from the prompt format alone.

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

A high heuristic score cannot override a failed security or license gate.

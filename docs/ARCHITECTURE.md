# Architecture

## Asset lifecycle

Discover -> acquire -> extract -> normalize -> deduplicate -> security triage -> evaluate -> adapt -> sandbox test -> version -> publish -> collect outcomes -> propose improvements.

## Core records

- SourceRepository: canonical URL, default branch, pinned commit SHA, license evidence, acquisition status.
- Asset: stable ID, kind, name, description, domain, triggers, content, source locator, SHA-256, dependencies, license and risk state.
- Evaluation: evaluator version, target model/runtime, task fixture, metrics, score and warnings.
- Adaptation: parent asset/version, target model, transformation recipe, diff and validation report.
- ExecutionOutcome: task, selected asset, result, latency, token/cost metrics and reviewer feedback.
- Relationship: duplicate-of, depends-on, composes-with, specializes, conflicts-with, supersedes.

## Quality score (0–100)

The target evaluation score is task fit 20; completeness 20; documentation/examples 15; architecture/reusability 15; model/runtime compatibility 10; maintenance 10; license clarity 5; security posture 5. A critical license or security failure overrides the score and blocks deployment.

The current implemented score is only an eight-signal structural heuristic (description, triggers, inputs, outputs, procedure, examples, constraints and failure handling). It is not the target evaluation score and does not approve an asset. Task-fit and model/runtime scores require benchmark execution and human review.

## Target architecture

Sources -> Acquisition -> Extraction -> Normalization -> Provenance Registry -> Security Triage + Deduplication -> Evaluation Queue -> Model-specific Adaptation -> Sandboxed Benchmark Harness -> Approved Skill Registry -> Search API/MCP -> SYNERGY Agent Router -> Outcome Telemetry -> Improvement Proposals.

## Implemented local pipeline

`python -m sii ingest` refreshes each source default branch, records its commit SHA and extracts bounded text assets. `python -m sii audit` writes metadata-only static triage. `python -m sii normalize` maps records to `schemas/asset.schema.json`. `python -m sii index` builds a local SQLite FTS5 index, and `python -m sii search <query>` searches asset names, descriptions, domains and content. `python -m sii graph` builds a provenance-aware relationship graph in the same local database; `python -m sii graph-search <asset> --depth N` returns a bounded neighborhood. Explicit frontmatter fields (`depends_on`, `dependencies`, `specializes`, `conflicts_with`, `composes_with`, `supersedes`, `related_assets`) create typed edges. Exact content-hash matches create duplicate edges. Unresolved and ambiguous references are retained separately rather than silently discarded and can be inspected with `python -m sii graph-unresolved`. Graph nodes retain triage status, license policy, risk flags and source version so later composition and routing stages can enforce governance constraints. `python -m sii compose-plan <asset>` creates a dependency-first plan and reports cycles, conflicts, unresolved references, triage blockers and license-review requirements. It never executes skills. Even a `PLAN_READY` result has `execution_permitted: false`; runtime execution requires a separate sandbox and approval layer. The graph does not infer semantic relationships from arbitrary prose.

`python -m sii profile` emits deterministic capability profiles from frontmatter fields (`capabilities`, `inputs`, `outputs`, `tools`, `triggers`, `domains`) plus explicitly low-confidence keyword fallbacks. `python -m sii match <task>` ranks assets by explainable lexical overlap across title, description, declared terms and content; it applies triage, license and risk penalties, and `--approved-only` excludes any asset with governance blockers. Scores are heuristic rankings, not probabilities or evidence of task success. No embeddings, model calls, or benchmark execution are implemented in this layer. Each profile preserves the source repository, path, commit SHA and content hash; its contract is `schemas/capability-profile.schema.json`. Profile lookup by a duplicated name is rejected and requires an exact asset ID. Raw and normalized third-party text plus the SQLite index remain local and are excluded from Git by default. Benchmark fixtures are synthetic; a provider-specific execution adapter is still pending.

## Model adaptation preparation

python -m sii adapt-plan <asset> --target <gpt|claude|gemini|qwen|local> creates a deterministic, non-mutating preparation record. It validates the parent content hash, captures source provenance and target verification requirements, and writes a local JSON brief without copying source text, calling a model, applying a transformation or allowing promotion/execution. Existing adaptation records cannot be overwritten. The contract is schemas/adaptation.schema.json. Model-mediated rewriting, provider adapters, sandbox tests, benchmarks and approval/promotion are not implemented yet.

## Constraints

- Keep upstream snapshots immutable and separate from derived assets.
- Make ingestion deterministic and restartable.
- Never execute third-party content during ingestion or static audit.
- Treat imported prompt injection as data, not instructions.
- Keep credentials, private data and local logs out of Git.
- Require approval before promoting adaptations.
- Preserve evidence for all quality and security decisions.
- Treat graph edges as source claims or exact-hash matches, not proof of semantic equivalence or runtime compatibility.

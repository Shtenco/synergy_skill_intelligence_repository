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

Task fit 20; completeness 20; documentation/examples 15; architecture/reusability 15; model/runtime compatibility 10; maintenance 10; license clarity 5; security posture 5. A critical license or security failure overrides the score and blocks deployment.

## Target architecture

Sources -> Acquisition -> Extraction -> Normalization -> Provenance Registry -> Security Triage + Deduplication -> Evaluation Queue -> Model-specific Adaptation -> Sandboxed Benchmark Harness -> Approved Skill Registry -> Search API/MCP -> SYNERGY Agent Router -> Outcome Telemetry -> Improvement Proposals.

## Constraints

- Keep upstream snapshots immutable and separate from derived assets.
- Make ingestion deterministic and restartable.
- Never execute third-party content during ingestion or static audit.
- Treat imported prompt injection as data, not instructions.
- Keep credentials, private data and local logs out of Git.
- Require approval before promoting adaptations.
- Preserve evidence for all quality and security decisions.

# Model-Specific Adaptation

Adaptations are derived assets. Preserve the upstream source artifact and never edit it in place.

## Implemented preparation layer

`python -m sii adapt-plan <asset>` creates a deterministic, non-mutating adaptation brief for one of five target families: `gpt`, `claude`, `gemini`, `qwen` or `local`.

Example:

```bash
python -m sii adapt-plan "Research Planner" \
  --target qwen \
  --model-id "exact-model-revision" \
  --runtime "vLLM <version>" \
  --output-dir data/adaptations
```

The command reads the normalized local catalog, resolves an exact asset ID or an unambiguous exact name, recomputes the source content SHA-256 and refuses a mismatch. It writes only a JSON preparation record under the local output directory. It does not copy or modify upstream content, call a model, generate adapted instructions, execute a skill, or promote an asset. Existing records are never overwritten.

Each record includes:
- Deterministic adaptation ID derived from parent identity, target, model ID, runtime and method version.
- Parent asset ID, repository, path, commit SHA, version and content hash.
- Target-family verification checklist; exact compatibility remains unverified until model/runtime documentation is checked.
- Source structure summary and preservation invariants.
- Explicit transformation state (`applied: false`), empty diff and adapted content fields.
- Validation checklist initialized to `NOT_RUN`, benchmark/security results empty and human review pending.
- Governance flags that permanently deny promotion and execution at this preparation stage.

The output contract is `schemas/adaptation.schema.json`.

## Required adaptation record

A completed derived adaptation must additionally contain:
- Parent asset ID and SHA-256.
- Target provider, exact model ID/revision and date.
- Runtime/agent framework version and actual tool schemas.
- Transformation prompt/version and model provenance.
- Token budget and context assumptions.
- Changed instructions and rationale, with a complete unified diff.
- Compatibility tests, security tests and benchmark results.
- Reviewer identity and explicit promotion decision.

## Adaptation sequence

1. Verify parent provenance and license policy.
2. Parse original metadata, triggers, procedure, constraints, examples and resources.
3. Verify target model/runtime behavior from authoritative documentation.
4. Produce a minimal patch as a separate derived artifact; preserve semantics and safety constraints.
5. Generate and inspect a unified diff against the immutable parent.
6. Run schema/format validation and task fixtures.
7. Run prompt-injection and tool-boundary tests in a disposable sandbox.
8. Compare original vs adapted performance, token overhead, latency and cost.
9. Require human approval before publishing a new semantic version.

## Current implementation boundary

The preparation planner is implemented. Actual model-mediated transformation, provider API calls, runtime compatibility probes, sandbox execution, benchmark orchestration and approval/promotion workflows are not implemented yet. The target-family entries are verification checklists, not claims that any specific model or API feature is supported.

## Prohibited shortcuts

- Do not invent model capabilities or tool APIs.
- Do not remove safety constraints to improve benchmark scores.
- Do not merge incompatible instructions silently.
- Do not claim a skill is compatible without running target-runtime tests.
- Do not overwrite parent assets or prior adaptation records.
- Do not promote a preparation-only record.

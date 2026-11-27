# Model-Specific Adaptation

Adaptations are derived assets. Preserve the upstream source artifact and never edit it in place.

## Required adaptation record
- Parent asset ID and SHA-256.
- Target provider, exact model ID and date.
- Runtime/agent framework and tool schema.
- Transformation prompt/version.
- Token budget and context assumptions.
- Changed instructions and rationale.
- Compatibility tests and benchmark results.
- Reviewer and promotion decision.

## Adaptation sequence
1. Parse the original skill into metadata, trigger conditions, procedure, constraints, examples and resources.
2. Identify target-model/runtime differences from documented capabilities only.
3. Produce a minimal patch; preserve semantics and safety constraints.
4. Generate a unified diff against the source.
5. Run format/schema validation and task fixtures.
6. Run prompt-injection and tool-boundary tests.
7. Compare original vs adapted performance and token overhead.
8. Publish a new semantic version only after review.

## Prohibited shortcuts
- Do not invent model capabilities or tool APIs.
- Do not remove safety constraints to improve benchmark scores.
- Do not merge incompatible instructions silently.
- Do not claim a skill is compatible without running target-runtime tests.

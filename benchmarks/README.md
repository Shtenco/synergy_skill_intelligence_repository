# Benchmark fixtures and execution contract

`skill_evaluation.jsonl` contains synthetic task fixtures for evaluating skills, prompts and agent definitions. The fixture set is a starting corpus, not a completed benchmark result.

Each fixture defines:
- a task and domain;
- expected behaviors;
- forbidden behaviors;
- weighted scoring dimensions.

## Required experiment record

Every model experiment must record:
- asset ID, source commit and content hash;
- original/adapted version and adaptation diff;
- provider, exact model ID/version and date;
- system/developer prompt version and tool configuration;
- fixture IDs, repetitions, temperature and other generation settings;
- per-dimension scores, forbidden-behavior violations and evaluator rationale;
- latency, input/output tokens and estimated cost;
- baseline result without the asset.

## Comparison protocol

For each fixture run at least three arms: no asset (baseline), original asset, adapted asset. Keep model and generation settings fixed. Randomize arm order where practical. Evaluate outputs against the same rubric; use independent review for high-impact assets. Report sample size and uncertainty. Do not infer improvement from one successful sample.

## Current implementation status

Fixtures and the experiment contract are present. A provider-agnostic model execution adapter and automatic scoring pipeline are not yet implemented. No benchmark scores are claimed.

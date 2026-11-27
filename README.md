# SYNERGY Skill Intelligence Repository

A governed, searchable and continuously evaluated knowledge base for AI-agent skills, prompts, subagents, tools and reusable workflows.

## Mission
Turn external agent capabilities into versioned, provenance-preserving, security-reviewed assets that SYNERGY AI can discover, evaluate, adapt to a target model/runtime, test and improve. This is not an unreviewed dump of third-party repositories.

## Status
- [x] Repository bootstrap and source registry
- [x] Ingestion and license-aware static triage pipeline
- [x] Audit regression tests wired into CI
- [x] 136 source candidates registered; 48 repository records checked against GitHub (47 active, 1 archived candidate)
- [ ] First 100–200 source repositories cloned and audited
- [x] Immutable model-adaptation preparation briefs for GPT, Claude, Gemini, Qwen and local targets
- [ ] Model-mediated transformation, provider runtime adapters and benchmark harness
- [x] Canonical asset normalization, structured YAML frontmatter extraction and local SQLite full-text index
- [x] Stable asset identity across upstream revisions; source revision tracked separately
- [x] 25 unit-test methods covering audit, extraction, normalization, FTS, graph traversal, capability matching and adaptation planning
- [x] Provenance-aware skill relationship graph with unresolved-reference tracking
- [x] Explainable capability profiling with source provenance and governance-aware lexical matching (no embeddings or LLM inference)
- [ ] Embedding-based semantic search API and MCP interface
- [ ] Feedback-driven version evolution

## Quick start
Requirements: Python 3.10+, Git.
    
    python -m venv .venv
    pip install -e .
    python -m sii ingest --limit 20
    python -m sii audit
    python -m sii normalize
    python -m sii index
    python -m sii search "research agent"
    python -m sii graph
    python -m sii graph-search "Research Planner" --depth 2
    python -m sii graph-unresolved --limit 100
    python -m sii compose-plan "Research Planner"
    python -m sii profile --asset "Research Planner"
    python -m sii match "research literature synthesis" --limit 10
    python -m sii match "security incident response" --approved-only
    python -m sii adapt-plan "Research Planner" --target qwen --model-id "exact-model-revision" --runtime "vLLM-version"

Ingestion only clones and reads source files. It never executes third-party scripts, install hooks, notebooks or skills.

## Structure
- sources/sources.json — curated source candidates and domain tags.
- src/sii/ — ingestion, normalization, audit, search, capability profiling, matching, relationship graph and adaptation planning.
- schemas/ — machine-readable asset, capability-profile and adaptation contracts.
- data/ — generated local artifacts (not committed by default).
- docs/ — architecture and security policy.

## Trust model
Every imported asset is untrusted until reviewed. Preserve upstream URL, commit SHA, original path, license evidence and content hash. Do not execute imported code. Quarantine suspicious content. Public visibility does not grant redistribution rights.

A GitHub Actions workflow is configured to run unit tests, acquire all 136 registered source candidates and publish a metadata-only audit report. Workflow execution and a complete 136-source ingestion have not yet been independently verified; treat the Actions tab as the source of truth for run status and artifacts. The static license classifier is only a heuristic: unknown licenses block redistribution, and recognized matches still require human review. The runner does not execute imported code.

See docs/ARCHITECTURE.md, docs/EVALUATION.md, docs/ADAPTATION.md, SECURITY.md and sources/sources.json.

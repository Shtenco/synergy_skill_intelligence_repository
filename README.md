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
- [ ] Model-specific adaptation and benchmark harness
- [x] Canonical asset normalization and local SQLite full-text index
- [ ] Semantic search API and MCP interface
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

Ingestion only clones and reads source files. It never executes third-party scripts, install hooks, notebooks or skills.

## Structure
- sources/sources.json — curated source candidates and domain tags.
- src/sii/ — ingestion, normalization, audit and registry logic.
- schemas/ — machine-readable asset contract.
- data/ — generated local artifacts (not committed by default).
- docs/ — architecture and security policy.

## Trust model
Every imported asset is untrusted until reviewed. Preserve upstream URL, commit SHA, original path, license evidence and content hash. Do not execute imported code. Quarantine suspicious content. Public visibility does not grant redistribution rights.

A GitHub Actions workflow is configured to run unit tests, acquire all 136 registered source candidates and publish a metadata-only audit report. The static license classifier is only a heuristic: unknown licenses block redistribution, and recognized matches still require human review. Check the Actions tab for run status and artifacts. The runner does not execute imported code.

See docs/ARCHITECTURE.md, docs/EVALUATION.md, docs/ADAPTATION.md, SECURITY.md and sources/sources.json.

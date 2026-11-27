from __future__ import annotations

import json
import re

from .index import NORMALIZED, _frontmatter

TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_+-]{1,}|[\u0400-\u04ff]{2,}", re.UNICODE)
STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "your",
    "you", "are", "use", "using", "via", "will", "can", "all", "not",
    "как", "для", "или", "это", "при", "что", "если", "его", "их",
    "на", "по", "из", "от", "до", "без", "над", "под",
}
DECLARED_FIELDS = ("capabilities", "inputs", "outputs", "tools", "triggers", "domains")


def _strings(value):
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    result = []
    for item in values:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
    return result


def _tokens(value):
    return {
        token.casefold() for token in TOKEN_RE.findall(str(value).casefold())
        if token.casefold() not in STOPWORDS
    }


def profile_asset(asset):
    """Produce an explainable structural capability profile, not an LLM judgment."""
    content = asset.get("content", "")
    metadata = _frontmatter(content)
    declared = {
        field: _strings(metadata.get(field))
        for field in DECLARED_FIELDS
    }
    title = asset.get("name", "")
    description = asset.get("description", "")
    corpus = "\n".join([
        title, description,
        *declared["capabilities"], *declared["tools"],
        *declared["inputs"], *declared["outputs"],
        *declared["triggers"], *declared["domains"],
    ])
    terms = sorted(_tokens(corpus))
    text_tokens = _tokens(content)
    evidence = {}
    for field in ("capabilities", "tools", "inputs", "outputs", "triggers"):
        if declared[field]:
            evidence[field] = {
                "source": "frontmatter",
                "values": declared[field],
            }
    if not evidence.get("capabilities"):
        # Fallback labels are explicitly heuristic and carry no approval semantics.
        heuristic = []
        probes = {
            "code_generation": {"code", "implement", "programming", "refactor", "debug"},
            "research_synthesis": {"research", "literature", "paper", "synthesis", "evidence"},
            "data_analysis": {"dataset", "analytics", "statistics", "sql", "pandas"},
            "security_review": {"security", "vulnerability", "threat", "audit", "owasp"},
            "marketing_content": {"marketing", "campaign", "copywriting", "seo", "content"},
            "financial_analysis": {"finance", "financial", "trading", "portfolio", "risk"},
            "workflow_orchestration": {"workflow", "orchestration", "pipeline", "steps", "automation"},
        }
        for capability, vocabulary in probes.items():
            hits = sorted(text_tokens.intersection(vocabulary))
            if hits:
                heuristic.append({"name": capability, "evidence_terms": hits})
        evidence["heuristic_capabilities"] = {
            "source": "keyword_rules",
            "confidence": "LOW",
            "values": heuristic,
        }

    profile = {
        "asset_id": asset.get("asset_id"),
        "name": title,
        "kind": asset.get("kind"),
        "source": {
            "repository": asset.get("source", {}).get("repository"),
            "path": asset.get("source", {}).get("path"),
            "commit_sha": asset.get("source", {}).get("commit_sha"),
            "content_sha256": asset.get("content_sha256"),
        },
        "declared": declared,
        "capability_terms": terms,
        "domain": asset.get("domain", []),
        "evidence": evidence,
        "governance": {
            "triage_status": asset.get("triage_status", "NEEDS_REVIEW"),
            "license_policy": asset.get("license_policy", "BLOCK_REDISTRIBUTION"),
            "risk_flags": asset.get("risk_flags", []),
            "automated_approval": False,
        },
        "method": "frontmatter_plus_deterministic_keyword_rules",
        "limitations": [
            "No embedding model or LLM inference is used.",
            "Keyword evidence is not proof of capability or task success.",
            "Benchmark execution and human review remain mandatory.",
        ],
    }
    return profile


def profile_catalog(rows=None):
    if rows is None:
        if not NORMALIZED.exists():
            raise SystemExit("Run sii normalize first")
        with NORMALIZED.open(encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
    return [profile_asset(row) for row in rows]


def match_assets(query, rows=None, limit=10, include_unreviewed=True):
    """Rank assets using transparent lexical/domain/capability evidence only."""
    if rows is None:
        if not NORMALIZED.exists():
            raise SystemExit("Run sii normalize first")
        with NORMALIZED.open(encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
    query_terms = _tokens(query)
    if not query_terms:
        return []
    ranked = []
    for asset in rows:
        profile = profile_asset(asset)
        title_terms = _tokens(asset.get("name", ""))
        description_terms = _tokens(asset.get("description", ""))
        declared_terms = _tokens(" ".join(
            value
            for field in DECLARED_FIELDS
            for value in profile["declared"].get(field, [])
        ))
        content_terms = _tokens(asset.get("content", "")[:50000])
        overlap_title = query_terms & title_terms
        overlap_description = query_terms & description_terms
        overlap_declared = query_terms & declared_terms
        overlap_content = query_terms & content_terms
        if not (overlap_title or overlap_description or overlap_declared or overlap_content):
            continue

        # Explainable heuristic weights, deliberately not calibrated as probabilities.
        coverage = len(overlap_content) / max(1, len(query_terms))
        score = (
            35 * len(overlap_title) / max(1, len(query_terms))
            + 25 * len(overlap_description) / max(1, len(query_terms))
            + 25 * len(overlap_declared) / max(1, len(query_terms))
            + 15 * coverage
        )
        domains = set(asset.get("domain", []))
        domain_hits = sorted(domain for domain in domains if _tokens(domain) & query_terms)
        if domain_hits:
            score += 5
        governance = profile["governance"]
        blockers = []
        if governance["triage_status"] in {"QUARANTINED", "REJECTED"}:
            blockers.append("ASSET_QUARANTINED_OR_REJECTED")
            score -= 100
        elif governance["triage_status"] not in {"APPROVED", "APPROVED_FOR_TEST"}:
            blockers.append("HUMAN_REVIEW_REQUIRED")
            score -= 10
        if governance["license_policy"] == "BLOCK_REDISTRIBUTION":
            blockers.append("LICENSE_BLOCKS_REDISTRIBUTION")
            score -= 20
        elif governance["license_policy"] == "MANUAL_REVIEW_REQUIRED":
            blockers.append("LICENSE_REQUIRES_HUMAN_REVIEW")
            score -= 5
        if governance["risk_flags"]:
            blockers.append("STATIC_RISK_FLAGS_PRESENT")
            score -= min(15, 3 * len(governance["risk_flags"]))
        if not include_unreviewed and blockers:
            continue

        ranked.append({
            "asset_id": asset.get("asset_id"),
            "name": asset.get("name"),
            "kind": asset.get("kind"),
            "score": round(max(0.0, min(100.0, score)), 2),
            "score_type": "heuristic_not_probability",
            "matched_terms": {
                "title": sorted(overlap_title),
                "description": sorted(overlap_description),
                "declared_capability_or_tool": sorted(overlap_declared),
                "content": sorted(overlap_content),
                "domain": domain_hits,
            },
            "governance_blockers": blockers,
            "triage_status": governance["triage_status"],
            "license_policy": governance["license_policy"],
            "benchmark_verified": False,
            "automated_approval": False,
        })
    ranked.sort(key=lambda row: (-row["score"], row["name"] or "", row["asset_id"] or ""))
    return ranked[:max(1, min(int(limit), 100))]

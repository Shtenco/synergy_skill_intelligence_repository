from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW_CATALOG = DATA / "catalog.jsonl"
AUDIT_REPORT = DATA / "audit_report.jsonl"
NORMALIZED = DATA / "normalized_catalog.jsonl"
DB_PATH = DATA / "skills.sqlite3"


def _frontmatter(content):
    """Parse a safe subset of YAML frontmatter commonly used by skill files.

    Supports scalar fields, quoted scalars, inline lists and indented list items.
    YAML tags, anchors, aliases and arbitrary YAML expressions are not evaluated.
    """
    if not content.startswith("---"):
        return {}
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", content, re.S)
    if not match:
        return {}

    def scalar(value):
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"\"", "'"}:
            value = value[1:-1]
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            if not inner:
                return []
            parts = re.split(r",(?=(?:[^\"']|\"[^\"]*\"|'[^']*')*$)", inner)
            return [scalar(item) for item in parts]
        return value

    values = {}
    active_list = None
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1].isspace():
            stripped = line.strip()
            if active_list and stripped.startswith("- "):
                values[active_list].append(scalar(stripped[2:]))
            continue
        if ":" not in line:
            active_list = None
            continue
        key, raw_value = line.split(":", 1)
        key = key.strip().lower().replace("-", "_")
        raw_value = raw_value.strip()
        if not raw_value:
            values[key] = []
            active_list = key
        else:
            values[key] = scalar(raw_value)
            active_list = None
    return values


def _description(content, metadata):
    if metadata.get("description"):
        return metadata["description"][:1000]
    for line in content.splitlines():
        line = line.strip().lstrip("#").strip()
        if line and line != "---":
            return line[:1000]
    return ""


def _domain(text):
    rules = {
        "software-development": ("code", "coding", "programming", "git", "software", "debug"),
        "research": ("research", "literature", "paper", "scientific", "hypothesis"),
        "data-analysis": ("data analysis", "dataset", "sql", "pandas", "analytics"),
        "security": ("security", "vulnerability", "threat", "pentest", "owasp"),
        "marketing": ("marketing", "seo", "campaign", "social media", "copywriting"),
        "finance": ("finance", "trading", "financial", "accounting", "portfolio"),
        "design": ("design", "figma", "ux", "ui", "wireframe"),
    }
    lowered = text.lower()
    return [name for name, terms in rules.items() if any(term in lowered for term in terms)]


def _relationship_metadata(metadata):
    """Return normalized, declarative relationship references from frontmatter."""
    aliases = {
        "dependencies": "DEPENDS_ON",
        "depends_on": "DEPENDS_ON",
        "specializes": "SPECIALIZES",
        "conflicts_with": "CONFLICTS_WITH",
        "composes_with": "COMPOSES_WITH",
        "supersedes": "SUPERSEDES",
        "related_assets": "RELATED_TO",
    }
    relationships = []
    for key, relation_type in aliases.items():
        value = metadata.get(key)
        if not value:
            continue
        refs = value if isinstance(value, list) else [value]
        for ref in refs:
            if isinstance(ref, str) and ref.strip():
                relationships.append({"type": relation_type, "target": ref.strip()})
    unique = {(item["type"], item["target"]): item for item in relationships}
    return sorted(unique.values(), key=lambda item: (item["type"], item["target"].casefold()))


def normalize_records(raw_rows, audit_rows):
    audit_by_key = {(row.get("repository"), row.get("path"), row.get("content_sha256")): row for row in audit_rows}
    output = []
    for row in raw_rows:
        digest = row["content_sha256"]
        audit = audit_by_key.get((row.get("repository"), row.get("path"), digest), {})
        content = row.get("content", "")
        metadata = _frontmatter(content)
        path = row.get("path", "")
        name = metadata.get("name") or next(
            (line.strip().lstrip("#").strip() for line in content.splitlines()
             if line.strip().startswith("#")), Path(path).stem or "Untitled"
        )
        # Identity is the logical source location; revisions are tracked separately.
        asset_id = hashlib.sha256(
            f"{row.get('repository')}:{path}".encode()
        ).hexdigest()
        kind = row.get("kind", "unknown")
        if kind not in {"skill", "prompt", "system_prompt", "subagent", "workflow", "tool_spec", "agent_rule", "reference", "unknown"}:
            kind = "unknown"
        output.append({
            "asset_id": asset_id,
            "kind": kind,
            "name": name[:300],
            "description": _description(content, metadata),
            "domain": sorted(set(
                (metadata.get("domains", []) if isinstance(metadata.get("domains", []), list)
                 else [metadata["domains"]] if metadata.get("domains") else [])
                + _domain(name + "\n" + content[:12000])
            )),
            "triggers": (
                metadata.get("triggers", []) if isinstance(metadata.get("triggers", []), list)
                else [metadata["triggers"]] if metadata.get("triggers") else []
            ),
            "relationships": _relationship_metadata(metadata),
            "content": content,
            "source": {
                "repository": row.get("repository", ""),
                "path": path,
                "branch": row.get("branch", ""),
                "commit_sha": row.get("commit_sha", ""),
                "license": audit.get("license_spdx_guess"),
            },
            "content_sha256": digest,
            "triage_status": audit.get("triage_status", "NEEDS_REVIEW"),
            "quality_score": audit.get("quality_score_heuristic"),
            "risk_flags": audit.get("risk_flags", []),
            "duplicate_of": audit.get("duplicate_of"),
            "version": metadata.get("version") or ("0.0.0+" + (row.get("commit_sha", "unknown")[:12])),
            "license_status": audit.get("license_status", "UNKNOWN"),
            "license_policy": audit.get("license_policy", "BLOCK_REDISTRIBUTION"),
        })
    return output


def normalize_catalog():
    if not RAW_CATALOG.exists():
        raise SystemExit("Run sii ingest first")
    raw_rows = [json.loads(line) for line in RAW_CATALOG.read_text(encoding="utf-8").splitlines() if line]
    audit_rows = []
    if AUDIT_REPORT.exists():
        audit_rows = [json.loads(line) for line in AUDIT_REPORT.read_text(encoding="utf-8").splitlines() if line]
    rows = normalize_records(raw_rows, audit_rows)
    with NORMALIZED.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Normalized {len(rows)} assets into {NORMALIZED}")
    return rows


def build_index():
    if not NORMALIZED.exists():
        normalize_catalog()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("DROP TABLE IF EXISTS assets")
        conn.execute("DROP TABLE IF EXISTS assets_fts")
        conn.execute("""CREATE TABLE assets (
            asset_id TEXT PRIMARY KEY, name TEXT, description TEXT, kind TEXT,
            domain TEXT, repository TEXT, path TEXT, triage_status TEXT,
            quality_score REAL, content_sha256 TEXT
        )""")
        conn.execute("""CREATE VIRTUAL TABLE assets_fts USING fts5(
            asset_id UNINDEXED, name, description, domain, content, repository, path
        )""")
        with NORMALIZED.open(encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                conn.execute("INSERT OR REPLACE INTO assets VALUES (?,?,?,?,?,?,?,?,?,?)", (
                    row["asset_id"], row["name"], row["description"], row["kind"],
                    " ".join(row.get("domain", [])), row["source"]["repository"],
                    row["source"]["path"], row["triage_status"], row.get("quality_score"),
                    row["content_sha256"]
                ))
                conn.execute("INSERT INTO assets_fts VALUES (?,?,?,?,?,?,?)", (
                    row["asset_id"], row["name"], row["description"],
                    " ".join(row.get("domain", [])), row.get("content", ""),
                    row["source"]["repository"], row["source"]["path"]
                ))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        print(f"Indexed {count} assets in {DB_PATH}")
        return count
    finally:
        conn.close()


def search_assets(query, limit=20):
    if not DB_PATH.exists():
        build_index()
    tokens = re.findall(r"[\w-]{2,}", query, flags=re.UNICODE)
    if not tokens:
        return []
    match = " AND ".join('"' + token.replace('"', '""') + '"' for token in tokens)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("""
            SELECT a.asset_id, a.name, a.description, a.kind, a.domain,
                   a.repository, a.path, a.triage_status, a.quality_score,
                   bm25(assets_fts) AS relevance
            FROM assets_fts f JOIN assets a ON a.asset_id = f.asset_id
            WHERE assets_fts MATCH ?
            ORDER BY relevance ASC LIMIT ?
        """, (match, max(1, min(int(limit), 100)))).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

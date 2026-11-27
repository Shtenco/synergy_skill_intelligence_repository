from __future__ import annotations

import json
import sqlite3
from collections import defaultdict, deque

from .index import DB_PATH, NORMALIZED


RELATION_TYPES = {
    "DEPENDS_ON", "SPECIALIZES", "CONFLICTS_WITH",
    "COMPOSES_WITH", "SUPERSEDES", "RELATED_TO", "DUPLICATES",
}


def _aliases(asset):
    source = asset.get("source", {})
    repository = source.get("repository", "")
    path = source.get("path", "")
    values = {
        asset.get("asset_id", ""),
        asset.get("name", ""),
        f"{repository}:{path}" if repository and path else "",
        path,
    }
    return {value.strip().casefold() for value in values if isinstance(value, str) and value.strip()}


def _resolve(reference, aliases):
    candidates = aliases.get(str(reference).strip().casefold(), set())
    if len(candidates) == 1:
        return next(iter(candidates)), None
    if len(candidates) > 1:
        return None, "AMBIGUOUS"
    return None, "UNRESOLVED"


def build_skill_graph(rows=None):
    """Build a provenance-preserving graph from normalized assets.

    Only explicit frontmatter relations and exact content-hash duplicates become
    edges. No semantic relation is guessed from arbitrary prose.
    """
    if rows is None:
        if not NORMALIZED.exists():
            raise SystemExit("Run sii normalize first")
        with NORMALIZED.open(encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]

    assets = [row for row in rows if row.get("asset_id")]
    aliases = defaultdict(set)
    by_hash = defaultdict(list)
    for asset in assets:
        for alias in _aliases(asset):
            aliases[alias].add(asset["asset_id"])
        digest = asset.get("content_sha256")
        if digest:
            by_hash[digest].append(asset["asset_id"])

    edges = []
    unresolved = []
    for asset in assets:
        for relation in asset.get("relationships", []):
            relation_type = relation.get("type")
            target_ref = relation.get("target")
            if relation_type not in RELATION_TYPES or not isinstance(target_ref, str):
                continue
            target_id, issue = _resolve(target_ref, aliases)
            evidence = {
                "source": "frontmatter",
                "field": relation_type.lower(),
                "target_reference": target_ref,
                "source_repository": asset.get("source", {}).get("repository"),
                "source_path": asset.get("source", {}).get("path"),
                "source_commit": asset.get("source", {}).get("commit_sha"),
            }
            if issue:
                unresolved.append({
                    "source_asset_id": asset["asset_id"],
                    "relation_type": relation_type,
                    "target_reference": target_ref,
                    "status": issue,
                    "evidence": evidence,
                })
                continue
            edges.append((asset["asset_id"], target_id, relation_type, evidence))

    for digest, ids in by_hash.items():
        unique_ids = sorted(set(ids))
        if len(unique_ids) < 2:
            continue
        canonical = unique_ids[0]
        for duplicate_id in unique_ids[1:]:
            edges.append((duplicate_id, canonical, "DUPLICATES", {
                "source": "content_sha256",
                "content_sha256": digest,
                "resolution": "exact_hash_match",
            }))

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS graph_nodes (
                asset_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                kind TEXT,
                repository TEXT,
                path TEXT,
                content_sha256 TEXT,
                triage_status TEXT,
                license_policy TEXT,
                risk_flags_json TEXT NOT NULL DEFAULT '[]',
                version TEXT
            );
            CREATE TABLE IF NOT EXISTS graph_edges (
                source_asset_id TEXT NOT NULL,
                target_asset_id TEXT NOT NULL,
                relation_type TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                PRIMARY KEY (source_asset_id, target_asset_id, relation_type)
            );
            CREATE TABLE IF NOT EXISTS graph_unresolved (
                source_asset_id TEXT NOT NULL,
                relation_type TEXT NOT NULL,
                target_reference TEXT NOT NULL,
                status TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                PRIMARY KEY (source_asset_id, relation_type, target_reference)
            );
            CREATE INDEX IF NOT EXISTS idx_graph_edges_target
                ON graph_edges(target_asset_id, relation_type);
            CREATE INDEX IF NOT EXISTS idx_graph_edges_source
                ON graph_edges(source_asset_id, relation_type);
        """)
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(graph_nodes)")}
        for column, declaration in (
            ("license_policy", "TEXT"),
            ("risk_flags_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("version", "TEXT"),
        ):
            if column not in existing_columns:
                conn.execute(f"ALTER TABLE graph_nodes ADD COLUMN {column} {declaration}")
        conn.execute("DELETE FROM graph_edges")
        conn.execute("DELETE FROM graph_nodes")
        conn.execute("DELETE FROM graph_unresolved")
        conn.executemany(
            """INSERT INTO graph_nodes
               (asset_id, name, kind, repository, path, content_sha256,
                triage_status, license_policy, risk_flags_json, version)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            [(
                row["asset_id"], row.get("name", "Untitled"), row.get("kind"),
                row.get("source", {}).get("repository"),
                row.get("source", {}).get("path"), row.get("content_sha256"),
                row.get("triage_status"), row.get("license_policy"),
                json.dumps(row.get("risk_flags", []), ensure_ascii=False),
                row.get("version"),
            ) for row in assets],
        )
        conn.executemany(
            "INSERT OR IGNORE INTO graph_edges VALUES (?,?,?,?)",
            [(src, dst, kind, json.dumps(evidence, ensure_ascii=False, sort_keys=True))
             for src, dst, kind, evidence in edges],
        )
        conn.executemany(
            "INSERT OR REPLACE INTO graph_unresolved VALUES (?,?,?,?,?)",
            [(
                item["source_asset_id"], item["relation_type"],
                item["target_reference"], item["status"],
                json.dumps(item["evidence"], ensure_ascii=False, sort_keys=True),
            ) for item in unresolved],
        )
        conn.commit()
        return {
            "nodes": len(assets),
            "edges": conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0],
            "unresolved": conn.execute("SELECT COUNT(*) FROM graph_unresolved").fetchone()[0],
            "ambiguous": sum(1 for item in unresolved if item["status"] == "AMBIGUOUS"),
        }
    finally:
        conn.close()


def graph_neighbors(reference, depth=1):
    """Return a bounded breadth-first neighborhood for an exact asset ID or name."""
    depth = max(1, min(int(depth), 4))
    graph_tables = set()
    if DB_PATH.exists():
        probe = sqlite3.connect(DB_PATH)
        try:
            graph_tables = {row[0] for row in probe.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        finally:
            probe.close()
    if not {"graph_nodes", "graph_edges"}.issubset(graph_tables):
        build_skill_graph()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        matches = conn.execute(
            "SELECT asset_id FROM graph_nodes WHERE asset_id = ? OR lower(name) = lower(?)",
            (reference, reference),
        ).fetchall()
        if len(matches) != 1:
            return {"status": "NOT_FOUND" if not matches else "AMBIGUOUS", "nodes": [], "edges": []}
        start = matches[0]["asset_id"]
        seen = {start}
        queue = deque([(start, 0)])
        edge_rows = {}
        while queue:
            current, level = queue.popleft()
            if level >= depth:
                continue
            adjacent = conn.execute("""
                SELECT e.source_asset_id, e.target_asset_id, e.relation_type,
                       e.evidence_json, n.asset_id AS neighbor_id, n.name, n.kind
                FROM graph_edges e
                JOIN graph_nodes n
                  ON n.asset_id = CASE WHEN e.source_asset_id = ? THEN e.target_asset_id
                                       ELSE e.source_asset_id END
                WHERE e.source_asset_id = ? OR e.target_asset_id = ?
            """, (current, current, current)).fetchall()
            for row in adjacent:
                key = (row["source_asset_id"], row["target_asset_id"], row["relation_type"])
                edge_rows[key] = {
                    "source_asset_id": row["source_asset_id"],
                    "target_asset_id": row["target_asset_id"],
                    "relation_type": row["relation_type"],
                    "evidence": json.loads(row["evidence_json"]),
                }
                neighbor = row["neighbor_id"]
                if neighbor not in seen:
                    seen.add(neighbor)
                    queue.append((neighbor, level + 1))
        placeholders = ",".join("?" for _ in seen)
        node_rows = conn.execute(
            f"SELECT asset_id, name, kind, repository, path, triage_status, license_policy, risk_flags_json, version FROM graph_nodes WHERE asset_id IN ({placeholders})",
            tuple(seen),
        ).fetchall()
        return {
            "status": "OK",
            "nodes": [{**dict(row), "risk_flags": json.loads(row["risk_flags_json"])} for row in node_rows],
            "edges": list(edge_rows.values()),
        }
    finally:
        conn.close()

def graph_unresolved(limit=100):
    """List unresolved or ambiguous declared references for human curation."""
    graph_tables = set()
    if DB_PATH.exists():
        probe = sqlite3.connect(DB_PATH)
        try:
            graph_tables = {row[0] for row in probe.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        finally:
            probe.close()
    if not {"graph_unresolved", "graph_nodes"}.issubset(graph_tables):
        build_skill_graph()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("""
            SELECT u.source_asset_id, n.name AS source_name, u.relation_type,
                   u.target_reference, u.status, u.evidence_json
            FROM graph_unresolved u
            LEFT JOIN graph_nodes n ON n.asset_id = u.source_asset_id
            ORDER BY u.status, n.name, u.relation_type
            LIMIT ?
        """, (max(1, min(int(limit), 500)),)).fetchall()
        return [{
            **{key: row[key] for key in (
                "source_asset_id", "source_name", "relation_type",
                "target_reference", "status"
            )},
            "evidence": json.loads(row["evidence_json"]),
        } for row in rows]
    finally:
        conn.close()


def plan_composition(reference):
    """Create a dependency-first composition plan without executing any asset.

    The result is advisory: unresolved references, cycles, explicit conflicts,
    quarantine/rejection and license restrictions are surfaced as blockers.
    """
    graph_tables = set()
    if DB_PATH.exists():
        probe = sqlite3.connect(DB_PATH)
        try:
            graph_tables = {row[0] for row in probe.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        finally:
            probe.close()
    if not {"graph_nodes", "graph_edges", "graph_unresolved"}.issubset(graph_tables):
        build_skill_graph()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        roots = conn.execute(
            "SELECT * FROM graph_nodes WHERE asset_id = ? OR lower(name) = lower(?)",
            (reference, reference),
        ).fetchall()
        if len(roots) != 1:
            return {
                "status": "NOT_FOUND" if not roots else "AMBIGUOUS_ROOT",
                "root": reference, "execution_permitted": False,
                "ordered_assets": [], "conflicts": [], "cycles": [],
                "unresolved_dependencies": [], "unresolved_relationships": [], "governance_blockers": [],
            }
        root = roots[0]["asset_id"]
        node_rows = {
            row["asset_id"]: dict(row) for row in conn.execute(
                "SELECT * FROM graph_nodes"
            ).fetchall()
        }
        dependency_edges = conn.execute("""
            SELECT source_asset_id, target_asset_id
            FROM graph_edges WHERE relation_type = 'DEPENDS_ON'
        """).fetchall()
        dependencies = defaultdict(set)
        for edge in dependency_edges:
            dependencies[edge["source_asset_id"]].add(edge["target_asset_id"])

        selected = set()
        def collect(node_id):
            if node_id in selected:
                return
            selected.add(node_id)
            for dependency in dependencies.get(node_id, set()):
                collect(dependency)
        collect(root)

        order, visiting, visited, cycles = [], [], set(), []
        def visit(node_id):
            if node_id in visited:
                return
            if node_id in visiting:
                cycle = visiting[visiting.index(node_id):] + [node_id]
                cycles.append(cycle)
                return
            visiting.append(node_id)
            for dependency in sorted(dependencies.get(node_id, set())):
                visit(dependency)
            visiting.pop()
            visited.add(node_id)
            order.append(node_id)
        visit(root)

        conflict_rows = conn.execute("""
            SELECT source_asset_id, target_asset_id
            FROM graph_edges WHERE relation_type = 'CONFLICTS_WITH'
        """).fetchall()
        conflicts = []
        for edge in conflict_rows:
            left, right = edge["source_asset_id"], edge["target_asset_id"]
            if left in selected and right in selected:
                pair = tuple(sorted((left, right)))
                if pair not in [tuple(item["asset_ids"]) for item in conflicts]:
                    conflicts.append({
                        "asset_ids": list(pair),
                        "names": [node_rows[item]["name"] for item in pair],
                    })

        placeholders = ",".join("?" for _ in selected)
        unresolved_rows = conn.execute(
            f"""SELECT source_asset_id, relation_type, target_reference, status
                FROM graph_unresolved
                WHERE source_asset_id IN ({placeholders})""",
            tuple(selected),
        ).fetchall() if selected else []
        unresolved_relationships = [dict(row) for row in unresolved_rows]
        unresolved_dependencies = [
            item for item in unresolved_relationships
            if item["relation_type"] == "DEPENDS_ON"
        ]

        governance_blockers = []
        for node_id in selected:
            node = node_rows[node_id]
            if node.get("triage_status") in {"QUARANTINED", "REJECTED"}:
                governance_blockers.append({
                    "asset_id": node_id, "name": node["name"],
                    "reason": "ASSET_QUARANTINED_OR_REJECTED",
                })
            elif node.get("triage_status") not in {"APPROVED", "APPROVED_FOR_TEST"}:
                governance_blockers.append({
                    "asset_id": node_id, "name": node["name"],
                    "reason": "HUMAN_REVIEW_REQUIRED",
                })
            if node.get("license_policy") == "BLOCK_REDISTRIBUTION":
                governance_blockers.append({
                    "asset_id": node_id, "name": node["name"],
                    "reason": "LICENSE_BLOCKS_REDISTRIBUTION",
                })
            elif node.get("license_policy") == "MANUAL_REVIEW_REQUIRED":
                governance_blockers.append({
                    "asset_id": node_id, "name": node["name"],
                    "reason": "LICENSE_REQUIRES_HUMAN_REVIEW",
                })

        if cycles:
            status = "DEPENDENCY_CYCLE"
        elif conflicts:
            status = "CONFLICTING_DEPENDENCIES"
        elif unresolved_dependencies:
            status = "UNRESOLVED_DEPENDENCIES"
        elif unresolved_relationships:
            status = "UNRESOLVED_RELATIONSHIPS"
        elif governance_blockers:
            status = "REVIEW_REQUIRED"
        else:
            status = "PLAN_READY"

        ordered = [{
            "asset_id": node_id,
            "name": node_rows[node_id]["name"],
            "kind": node_rows[node_id]["kind"],
            "triage_status": node_rows[node_id]["triage_status"],
            "license_policy": node_rows[node_id]["license_policy"],
            "version": node_rows[node_id]["version"],
        } for node_id in order]
        return {
            "status": status,
            "root": root,
            "execution_permitted": False,
            "ordered_assets": ordered,
            "conflicts": conflicts,
            "cycles": cycles,
            "unresolved_dependencies": unresolved_dependencies,
            "unresolved_relationships": unresolved_relationships,
            "governance_blockers": governance_blockers,
        }
    finally:
        conn.close()

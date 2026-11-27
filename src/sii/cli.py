from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "sources" / "sources.json"
DATA = ROOT / "data"
CACHE = DATA / "source_repos"
CATALOG = DATA / "catalog.jsonl"
INGESTION_REPORT = DATA / "ingestion_status.jsonl"
MAX_FILE_BYTES = 512_000
MAX_LICENSE_BYTES = 128_000
MAX_ARTIFACTS_PER_REPO = 500
TEXT_SUFFIXES = {".md", ".txt", ".yaml", ".yml", ".json", ".toml", ".xml", ".prompt", ".jinja", ".j2", ".mdc"}


def run(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True)
    return p.stdout.rstrip("\n")


def classify_path(path):
    p = Path(path)
    name = p.name.lower()
    parts = {part.lower() for part in p.parts[:-1]}
    suffix = p.suffix.lower()

    if name in {"skill.md", "agents.md", "claude.md", "gemini.md"}:
        return "agent_rule" if name in {"agents.md", "claude.md", "gemini.md"} else "skill"
    if name.endswith((".subagent.md", ".agent.md")) or name in {"subagent.md", "agent.md"}:
        return "subagent"
    if "system" in name and "prompt" in name and suffix in TEXT_SUFFIXES:
        return "system_prompt"
    if suffix in {".prompt", ".jinja", ".j2"} or ("prompt" in name and suffix in TEXT_SUFFIXES):
        return "prompt"
    if ".github" in parts and "workflows" in parts and suffix in {".yml", ".yaml"}:
        return "workflow"
    if parts.intersection({"workflows", "workflow", "n8n", "zapier"}) and suffix in TEXT_SUFFIXES:
        return "workflow"
    if parts.intersection({"subagents", "sub-agents", "agents", ".claude/agents", ".github/agents"}) and suffix in TEXT_SUFFIXES:
        return "subagent"
    if "agents" in parts and suffix in TEXT_SUFFIXES:
        return "subagent"
    if parts.intersection({"tools", "tool_specs", "tool-specs", "openapi", "functions"}) and suffix in TEXT_SUFFIXES:
        return "tool_spec"
    if ("rules" in parts or (".cursor" in parts and "rules" in parts) or (".claude" in parts and "rules" in parts)) and suffix in TEXT_SUFFIXES:
        return "agent_rule"
    if parts.intersection({"prompt", "prompts", "system-prompts", "system_prompts"}) and suffix in TEXT_SUFFIXES:
        return "system_prompt" if "system" in "/".join(parts) else "prompt"
    if name in {"readme.md"} and parts.intersection({"skills", "agents", "prompts"}):
        return "reference"
    return None


def is_candidate(path):
    return classify_path(path)


def read_blob(repo_dir, revision_path, max_bytes):
    size = int(run(["git", "cat-file", "-s", revision_path], repo_dir))
    if size > max_bytes:
        return None, size
    raw = subprocess.run(
        ["git", "cat-file", "blob", revision_path],
        cwd=repo_dir, check=True, capture_output=True
    ).stdout
    return raw, size


def refresh_repository(src):
    dest = CACHE / src["repository"].replace("/", "__")
    if not dest.exists():
        run(["git", "clone", "--depth", "1", "--filter=blob:none", "--no-checkout",
             "--single-branch", src["url"], str(dest)])
    head_info = run(["git", "ls-remote", "--symref", "origin", "HEAD"], dest)
    branch_ref = next(
        (line.split()[1] for line in head_info.splitlines()
         if line.startswith("ref: ") and line.endswith(" HEAD")),
        None
    )
    if not branch_ref or not branch_ref.startswith("refs/heads/"):
        raise RuntimeError("Could not resolve upstream default branch")
    branch = branch_ref.removeprefix("refs/heads/")
    run(["git", "fetch", "--depth", "1", "origin", branch], dest)
    run(["git", "checkout", "--detach", "FETCH_HEAD"], dest)
    return dest, branch


def acquire(src, index, total):
    dest, branch = refresh_repository(src)
    commit = run(["git", "rev-parse", "HEAD"], dest)
    paths = run(["git", "ls-tree", "-r", "--name-only", "HEAD"], dest).splitlines()
    license_path = next((p for p in paths if Path(p).name.lower().startswith(("license", "copying"))), None)
    license_text = None
    if license_path:
        try:
            license_blob, _ = read_blob(dest, f"HEAD:{license_path}", MAX_LICENSE_BYTES)
            if license_blob is not None:
                license_text = license_blob.decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"  license evidence skipped {license_path}: {exc}")

    records = []
    for rel in paths:
        kind = classify_path(rel)
        if not kind or len(records) >= MAX_ARTIFACTS_PER_REPO:
            continue
        try:
            blob, size = read_blob(dest, f"HEAD:{rel}", MAX_FILE_BYTES)
            if blob is None:
                continue
            content = blob.decode("utf-8")
            records.append({
                "repository": src["repository"], "url": src["url"],
                "commit_sha": commit, "branch": branch, "license_file": license_path,
                "license_text": license_text, "path": rel, "kind": kind,
                "content_sha256": hashlib.sha256(blob).hexdigest(),
                "bytes": size, "content": content,
                "acquired_at": datetime.now(timezone.utc).isoformat()
            })
        except UnicodeDecodeError:
            continue
        except Exception as exc:
            print(f"  artifact skipped {rel}: {exc}")
    print(f"[{index}/{total}] OK {src['repository']} {commit[:10]} ({len(records)} artifacts)")
    return records


def write_catalog(records, refreshed_repositories):
    # Replace records for successfully refreshed sources; retain previous records for failed/unselected sources.
    existing = []
    if CATALOG.exists():
        with CATALOG.open(encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if row.get("repository") not in refreshed_repositories:
                        existing.append(row)
                except json.JSONDecodeError:
                    continue
    merged = existing + records
    DATA.mkdir(parents=True, exist_ok=True)
    with CATALOG.open("w", encoding="utf-8") as f:
        for row in merged:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(merged)


def main():
    parser = argparse.ArgumentParser(prog="sii")
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest", help="Acquire source repositories and extract agent assets")
    ingest.add_argument("--limit", type=int, default=0)
    ingest.add_argument("--priority", choices=["P0", "P1", "P2"])
    sub.add_parser("audit", help="Run static quality, license and risk triage")
    sub.add_parser("normalize", help="Convert acquired artifacts to the canonical asset schema")
    sub.add_parser("index", help="Build the local SQLite full-text search index")
    search = sub.add_parser("search", help="Search normalized assets")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)
    sub.add_parser("graph", help="Build the provenance-aware skill relationship graph")
    graph_search = sub.add_parser("graph-search", help="Show an asset's bounded graph neighborhood")
    graph_search.add_argument("asset")
    graph_search.add_argument("--depth", type=int, default=1)
    unresolved = sub.add_parser("graph-unresolved", help="List unresolved graph references for review")
    unresolved.add_argument("--limit", type=int, default=100)
    compose = sub.add_parser("compose-plan", help="Plan a governed dependency composition without execution")
    compose.add_argument("asset")
    profile = sub.add_parser("profile", help="Build explainable capability profiles")
    profile.add_argument("--asset", help="Optional exact asset ID or name")
    profile.add_argument("--limit", type=int, default=100)
    match = sub.add_parser("match", help="Rank assets against a task using lexical evidence")
    match.add_argument("query")
    match.add_argument("--limit", type=int, default=10)
    match.add_argument("--approved-only", action="store_true")
    adapt = sub.add_parser("adapt-plan", help="Create a non-mutating model adaptation brief")
    adapt.add_argument("asset", help="Exact asset ID or unambiguous asset name")
    adapt.add_argument("--target", required=True, choices=["gpt", "claude", "gemini", "qwen", "local"])
    adapt.add_argument("--model-id", help="Exact model ID or local model revision")
    adapt.add_argument("--runtime", help="Target runtime/framework and version")
    adapt.add_argument("--output-dir", default=str(DATA / "adaptations"))
    args = parser.parse_args()
    if args.command == "audit":
        from .audit import main as audit_main
        audit_main()
        return
    if args.command == "normalize":
        from .index import normalize_catalog
        normalize_catalog()
        return
    if args.command == "index":
        from .index import build_index
        build_index()
        return
    if args.command == "search":
        from .index import search_assets
        for item in search_assets(args.query, args.limit):
            print(json.dumps(item, ensure_ascii=False))
        return
    if args.command == "graph":
        from .graph import build_skill_graph
        print(json.dumps(build_skill_graph(), ensure_ascii=False, indent=2))
        return
    if args.command == "graph-search":
        from .graph import graph_neighbors
        print(json.dumps(graph_neighbors(args.asset, args.depth), ensure_ascii=False, indent=2))
        return
    if args.command == "graph-unresolved":
        from .graph import graph_unresolved
        print(json.dumps(graph_unresolved(args.limit), ensure_ascii=False, indent=2))
        return
    if args.command == "compose-plan":
        from .graph import plan_composition
        print(json.dumps(plan_composition(args.asset), ensure_ascii=False, indent=2))
        return
    if args.command == "profile":
        from .capabilities import profile_catalog
        profiles = profile_catalog()
        if args.asset:
            exact_ids = [item for item in profiles if item.get("asset_id") == args.asset]
            matches = exact_ids or [
                item for item in profiles
                if (item.get("name") or "").casefold() == args.asset.casefold()
            ]
            if len(matches) > 1:
                raise SystemExit("Ambiguous asset name; use the exact asset_id")
            profiles = matches
        for item in profiles[:max(1, min(args.limit, 500))]:
            print(json.dumps(item, ensure_ascii=False))
        return
    if args.command == "match":
        from .capabilities import match_assets
        for item in match_assets(args.query, limit=args.limit,
                                 include_unreviewed=not args.approved_only):
            print(json.dumps(item, ensure_ascii=False))
        return

    if args.command == "adapt-plan":
        from .adaptation import prepare_adaptation, write_adaptation
        from .index import NORMALIZED
        if not NORMALIZED.exists():
            raise SystemExit("Run sii normalize first")
        with NORMALIZED.open(encoding="utf-8") as handle:
            assets = [json.loads(line) for line in handle if line.strip()]
        exact_ids = [item for item in assets if item.get("asset_id") == args.asset]
        matches = exact_ids or [
            item for item in assets
            if (item.get("name") or "").casefold() == args.asset.casefold()
        ]
        if not matches:
            raise SystemExit("Asset not found; run sii normalize and check the asset ID")
        if len(matches) != 1:
            raise SystemExit("Ambiguous asset name; use the exact asset_id")
        proposal = prepare_adaptation(
            matches[0], args.target, model_id=args.model_id, runtime=args.runtime
        )
        destination = write_adaptation(proposal, args.output_dir)
        print(json.dumps({
            "adaptation_id": proposal["adaptation_id"],
            "status": proposal["status"],
            "output": str(destination),
            "promotion_permitted": proposal["governance"]["promotion_permitted"],
        }, ensure_ascii=False, indent=2))
        return

    sources = json.loads(REGISTRY.read_text(encoding="utf-8"))["sources"]
    if args.priority:
        sources = [s for s in sources if s["priority"] == args.priority]
    if args.limit:
        sources = sources[:args.limit]
    CACHE.mkdir(parents=True, exist_ok=True)
    records, refreshed, statuses = [], set(), []
    for i, src in enumerate(sources, 1):
        started_at = datetime.now(timezone.utc).isoformat()
        try:
            extracted = acquire(src, i, len(sources))
            records.extend(extracted)
            refreshed.add(src["repository"])
            statuses.append({
                "repository": src["repository"], "priority": src.get("priority"),
                "status": "INGESTED", "branch": extracted[0].get("branch") if extracted else None,
                "commit_sha": extracted[0].get("commit_sha") if extracted else None,
                "artifact_count": len(extracted), "started_at": started_at,
                "finished_at": datetime.now(timezone.utc).isoformat(), "error": None
            })
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"[:1000]
            print(f"[{i}/{len(sources)}] ERROR {src['repository']}: {message}")
            statuses.append({
                "repository": src["repository"], "priority": src.get("priority"),
                "status": "ERROR", "branch": None, "commit_sha": None,
                "artifact_count": 0, "started_at": started_at,
                "finished_at": datetime.now(timezone.utc).isoformat(), "error": message
            })
    DATA.mkdir(parents=True, exist_ok=True)
    with INGESTION_REPORT.open("w", encoding="utf-8") as report:
        for status in statuses:
            report.write(json.dumps(status, ensure_ascii=False) + "\\n")
    total = write_catalog(records, refreshed)
    failed = [item for item in statuses if item["status"] != "INGESTED"]
    zero_assets = [item["repository"] for item in statuses
                   if item["status"] == "INGESTED" and item["artifact_count"] == 0]
    print(json.dumps({
        "selected_sources": len(sources), "ingested": len(refreshed),
        "failed": len(failed), "repositories_with_zero_matching_artifacts": zero_assets,
        "catalog_assets": total, "status_report": str(INGESTION_REPORT)
    }, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(f"Ingestion incomplete: {len(failed)} of {len(sources)} selected repositories failed. See {INGESTION_REPORT}.")


if __name__ == "__main__":
    main()

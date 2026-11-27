from __future__ import annotations
import argparse, hashlib, json, subprocess
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[2]
REGISTRY=ROOT/"sources"/"sources.json"
DATA=ROOT/"data"
CACHE=DATA/"source_repos"
CATALOG=DATA/"catalog.jsonl"
MAX_FILE_BYTES=512_000

def run(cmd, cwd=None):
    p=subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True)
    return p.stdout.strip()

def main():
    parser=argparse.ArgumentParser(prog="sii")
    sub=parser.add_subparsers(dest="command", required=True)
    ingest=sub.add_parser("ingest", help="Clone source candidates and inventory skills/prompts")
    ingest.add_argument("--limit", type=int, default=0)
    ingest.add_argument("--priority", choices=["P0","P1","P2"])
    sub.add_parser("audit", help="Run static quality and risk triage")
    args=parser.parse_args()
    if args.command=="audit":
        from .audit import main as audit_main
        audit_main()
        return
    sources=json.loads(REGISTRY.read_text(encoding="utf-8"))["sources"]
    if args.priority: sources=[s for s in sources if s["priority"]==args.priority]
    if args.limit: sources=sources[:args.limit]
    CACHE.mkdir(parents=True, exist_ok=True)
    records=[]
    for i,src in enumerate(sources,1):
        dest=CACHE/src["repository"].replace("/","__")
        try:
            if not dest.exists():
                run(["git","clone","--depth","1","--single-branch",src["url"],str(dest)])
            commit=run(["git","rev-parse","HEAD"],dest)
            branch=run(["git","branch","--show-current"],dest)
            license_file=next((p.name for p in dest.iterdir() if p.is_file() and p.name.lower().startswith("license")),None)
            for p in dest.rglob("*"):
                if not p.is_file() or ".git" in p.parts or p.stat().st_size>MAX_FILE_BYTES: continue
                lower=p.name.lower()
                is_skill=p.name.upper() in {"SKILL.MD","AGENTS.MD","CLAUDE.MD","GEMINI.MD"}
                is_prompt=lower.endswith((".prompt",".prompt.md",".jinja",".j2")) or ("prompt" in lower and p.suffix.lower() in {".md",".txt",".yaml",".yml"})
                if not (is_skill or is_prompt): continue
                raw=p.read_bytes()
                try: content=raw.decode("utf-8")
                except UnicodeDecodeError: continue
                records.append({"repository":src["repository"],"url":src["url"],"commit_sha":commit,"branch":branch,"license_file":license_file,"path":p.relative_to(dest).as_posix(),"kind":"skill" if is_skill else "prompt","content_sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"content":content,"acquired_at":datetime.now(timezone.utc).isoformat()})
            print(f"[{i}/{len(sources)}] OK {src['repository']} {commit[:10]}")
        except Exception as exc:
            print(f"[{i}/{len(sources)}] ERROR {src['repository']}: {exc}")
    DATA.mkdir(parents=True,exist_ok=True)
    with CATALOG.open("w",encoding="utf-8") as f:
        for row in records: f.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(f"Inventoried {len(records)} assets from {len(sources)} sources. Catalog: {CATALOG}")

if __name__=="__main__": main()

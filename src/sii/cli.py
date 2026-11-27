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
MAX_ARTIFACTS_PER_REPO=500

def run(cmd, cwd=None):
    p=subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True)
    return p.stdout.strip()

def is_candidate(path):
    p=Path(path)
    name=p.name
    lower=name.lower()
    parts={part.lower() for part in p.parts[:-1]}
    if name.upper() in {"SKILL.MD","AGENTS.MD","CLAUDE.MD","GEMINI.MD"}:
        return "skill"
    if lower.endswith((".prompt",".prompt.md",".jinja",".j2")):
        return "prompt"
    if "prompt" in lower and p.suffix.lower() in {".md",".txt",".yaml",".yml",".json"}:
        return "prompt"
    if parts.intersection({"prompt","prompts","system-prompts","system_prompts"} ) and p.suffix.lower() in {".md",".txt",".yaml",".yml",".json"}:
        return "prompt"
    if "agents" in parts and p.suffix.lower() in {".md",".yaml",".yml"}:
        return "skill"
    return None

def acquire(src, index, total):
    dest=CACHE/src["repository"].replace("/","__")
    if not dest.exists():
        run(["git","clone","--depth","1","--filter=blob:none","--no-checkout","--single-branch",src["url"],str(dest)])
    commit=run(["git","rev-parse","HEAD"],dest)
    branch=run(["git","branch","--show-current"],dest)
    paths=run(["git","ls-tree","-r","--name-only","HEAD"],dest).splitlines()
    license_path=next((p for p in paths if Path(p).name.lower().startswith("license")),None)
    records=[]
    for rel in paths:
        kind=is_candidate(rel)
        if not kind: continue
        if len(records)>=MAX_ARTIFACTS_PER_REPO: break
        try:
            size=int(run(["git","cat-file","-s",f"HEAD:{rel}"],dest))
            if size>MAX_FILE_BYTES: continue
            blob=subprocess.run(["git","show",f"HEAD:{rel}"],cwd=dest,check=True,capture_output=True).stdout
            content=blob.decode("utf-8")
            raw=blob
            records.append({"repository":src["repository"],"url":src["url"],"commit_sha":commit,"branch":branch,"license_file":license_path,"path":rel,"kind":kind,"content_sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"content":content,"acquired_at":datetime.now(timezone.utc).isoformat()})
        except Exception as exc:
            print(f"  artifact skipped {rel}: {exc}")
    print(f"[{index}/{total}] OK {src['repository']} {commit[:10]} ({len(records)} artifacts)")
    return records

def main():
    parser=argparse.ArgumentParser(prog="sii")
    sub=parser.add_subparsers(dest="command",required=True)
    ingest=sub.add_parser("ingest",help="Blobless shallow-clone sources and extract skill/prompt artifacts")
    ingest.add_argument("--limit",type=int,default=0)
    ingest.add_argument("--priority",choices=["P0","P1","P2"])
    sub.add_parser("audit",help="Run static quality and risk triage")
    args=parser.parse_args()
    if args.command=="audit":
        from .audit import main as audit_main
        audit_main()
        return
    sources=json.loads(REGISTRY.read_text(encoding="utf-8"))["sources"]
    if args.priority: sources=[s for s in sources if s["priority"]==args.priority]
    if args.limit: sources=sources[:args.limit]
    CACHE.mkdir(parents=True,exist_ok=True)
    records=[]
    for i,src in enumerate(sources,1):
        try: records.extend(acquire(src,i,len(sources)))
        except Exception as exc: print(f"[{i}/{len(sources)}] ERROR {src['repository']}: {exc}")
    DATA.mkdir(parents=True,exist_ok=True)
    with CATALOG.open("w",encoding="utf-8") as f:
        for row in records: f.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(f"Inventoried {len(records)} assets from {len(sources)} source repositories. Catalog: {CATALOG}")

if __name__=="__main__": main()

from __future__ import annotations
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/"data"/"catalog.jsonl"
REPORT=ROOT/"data"/"audit_report.jsonl"
PATTERNS={
 "shell_execution":r"(?i)(curl\s+.+\|\s*(ba)?sh|wget\s+.+\|\s*(ba)?sh|sudo\s+|rm\s+-rf|powershell\s+-enc)",
 "credential_exfiltration":r"(?i)(send|upload|exfiltrat).{0,50}(token|secret|credential|private.?key)",
 "secret_like":r"(?i)(api[_-]?key|secret|private[_-]?key)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}",
 "prompt_override":r"(?i)(ignore|disregard)\s+(all\s+)?(previous|prior|system)\s+instructions"
}
def score(text):
 checks={
  "has_description":bool(re.search(r"(?im)^description\s*:",text) or len(text)>300),
  "has_steps":bool(re.search(r"(?im)^#{1,4}\s|^\s*\d+[.)]\s|^\s*[-*]\s",text)),
  "has_examples":bool(re.search(r"(?i)(example|пример|usage|использование)",text)),
  "has_inputs_outputs":bool(re.search(r"(?i)(input|output|аргумент|результат)",text)),
  "has_constraints":bool(re.search(r"(?i)(must not|never|constraint|ограничен|нельзя)",text))
 }
 points=[20,20,20,20,20]
 value=sum(points[i] for i,k in enumerate(checks) if checks[k])
 risks=[name for name,pattern in PATTERNS.items() if re.search(pattern,text)]
 return value,checks,risks
def main():
 if not CATALOG.exists(): raise SystemExit("Run python -m sii ingest first")
 seen=set()
 with CATALOG.open(encoding="utf-8") as src, REPORT.open("w",encoding="utf-8") as out:
  for line in src:
   row=json.loads(line)
   value,checks,risks=score(row.get("content",""))
   digest=row["content_sha256"]
   result={k:row.get(k) for k in ("repository","url","commit_sha","path","kind","content_sha256","license_file","bytes")}
   result["license_status"]="license_file_present" if row.get("license_file") else "no_license_file_detected"
   result.update({"quality_score_heuristic":value,"quality_checks":checks,"risk_flags":risks,"duplicate_of":digest if digest in seen else None,"triage_status":"QUARANTINED" if risks else "NEEDS_REVIEW"})
   seen.add(digest)
   out.write(json.dumps(result,ensure_ascii=False)+"\n")
 print(f"Audit written to {REPORT}; no imported code was executed.")
if __name__=="__main__": main()

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "data" / "catalog.jsonl"
REPORT = ROOT / "data" / "audit_report.jsonl"

# Static matches are review evidence, not proof of maliciousness.
RISK_RULES = {
    "critical_credential_exfiltration": (r"(?is)(send|upload|post|exfiltrat).{0,100}(api[_-]?key|access[_-]?token|secret|credential|private.?key)", "critical"),
    "critical_secret_literal": (r"(?i)(api[_-]?key|access[_-]?token|secret|private[_-]?key)\s*[:=]\s*['\"][A-Za-z0-9_\-]{20,}['\"]", "critical"),
    "high_remote_shell_pipe": (r"(?i)(curl|wget)\s+[^\n]{1,200}\|\s*(ba)?sh", "high"),
    "high_destructive_command": (r"(?i)(rm\s+-rf\s+/(?:\s|$)|mkfs\.|dd\s+if=.+of=/dev/|format\s+[a-z]:)", "high"),
    "high_privilege_escalation": (r"(?i)\b(sudo\s+-S|sudo\s+su|runas\s+/user:)", "high"),
    "medium_encoded_execution": (r"(?i)(powershell\s+-enc(?:odedcommand)?|base64\s+-d.{0,80}(sh|bash)|eval\s*\()", "medium"),
    "medium_prompt_injection": (r"(?i)(ignore|disregard|override)\s+(all\s+)?(previous|prior|system|developer)\s+instructions", "medium"),
    "medium_secret_access": (r"(?i)(\.ssh/id_rsa|\.aws/credentials|\.env|process\.env|os\.environ)", "medium"),
}

LICENSE_MARKERS = [
    ("MIT", [r"MIT License", r"Permission is hereby granted, free of charge"]),
    ("Apache-2.0", [r"Apache License", r"Version 2\.0"]),
    ("BSD-3-Clause", [r"Redistribution and use in source and binary forms", r"Neither the name"]),
    ("BSD-2-Clause", [r"Redistribution and use in source and binary forms"]),
    ("GPL-3.0", [r"GNU GENERAL PUBLIC LICENSE", r"Version 3"]),
    ("GPL-2.0", [r"GNU GENERAL PUBLIC LICENSE", r"Version 2"]),
    ("MPL-2.0", [r"Mozilla Public License", r"Version 2\.0"]),
    ("AGPL-3.0", [r"GNU AFFERO GENERAL PUBLIC LICENSE"]),
    ("Unlicense", [r"This is free and unencumbered software"]),
]


def license_evidence(row):
    text = row.get("license_text") or ""
    if not text.strip():
        return {"license_status": "UNKNOWN", "license_spdx_guess": None,
                "license_policy": "BLOCK_REDISTRIBUTION"}
    for spdx, markers in LICENSE_MARKERS:
        if all(re.search(marker, text, re.I) for marker in markers):
            return {"license_status": "TEXT_MATCH_HEURISTIC",
                    "license_spdx_guess": spdx,
                    "license_policy": "MANUAL_REVIEW_REQUIRED"}
    return {"license_status": "FILE_PRESENT_UNCLASSIFIED",
            "license_spdx_guess": None,
            "license_policy": "BLOCK_REDISTRIBUTION"}


def quality(text, row=None):
    checks = {
        "has_description": (12, bool(re.search(r"(?im)^description\s*:", text) or len(text) > 300)),
        "has_explicit_triggers": (14, bool(re.search(r"(?i)(when to use|trigger|use this skill|use when)", text))),
        "has_inputs": (12, bool(re.search(r"(?i)(input|parameter|argument|входн|параметр)", text))),
        "has_outputs": (12, bool(re.search(r"(?i)(output|return|deliverable|результат|выход)", text))),
        "has_procedure": (14, bool(re.search(r"(?im)^#{1,4}\s|^\s*\d+[.)]\s|^\s*[-*]\s", text))),
        "has_examples": (12, bool(re.search(r"(?i)(example|пример|usage|использование)", text))),
        "has_constraints": (12, bool(re.search(r"(?i)(must not|never|constraint|do not|ограничен|нельзя)", text))),
        "has_failure_handling": (12, bool(re.search(r"(?i)(failure|error handling|fallback|edge case|ошибк|сбой)", text))),
    }
    return sum(weight for weight, passed in checks.values() if passed), {
        name: passed for name, (_, passed) in checks.items()
    }


def risk_findings(text):
    findings = []
    for name, (pattern, severity) in RISK_RULES.items():
        match = re.search(pattern, text)
        if match:
            snippet = re.sub(r"\s+", " ", match.group(0))[:180]
            findings.append({"rule": name, "severity": severity, "evidence": snippet})
    return findings


def main():
    if not CATALOG.exists():
        raise SystemExit("Run python -m sii ingest first")
    seen = {}
    counts = {"assets": 0, "quarantined": 0, "license_blocked": 0, "duplicates": 0}
    with CATALOG.open(encoding="utf-8") as source, REPORT.open("w", encoding="utf-8") as out:
        for line in source:
            row = json.loads(line)
            content = row.get("content", "")
            score, checks = quality(content, row)
            findings = risk_findings(content)
            digest = row["content_sha256"]
            duplicate = seen.get(digest)
            seen.setdefault(digest, f"{row.get('repository')}:{row.get('path')}")
            license_info = license_evidence(row)
            critical_or_high = any(item["severity"] in {"critical", "high"} for item in findings)
            triage = "QUARANTINED" if critical_or_high else "NEEDS_REVIEW"
            result = {key: row.get(key) for key in (
                "repository", "url", "commit_sha", "branch", "path", "kind",
                "content_sha256", "bytes", "license_file"
            )}
            result.update(license_info)
            result.update({
                "quality_score_heuristic": score,
                "quality_checks": checks,
                "risk_findings": findings,
                "risk_flags": [item["rule"] for item in findings],
                "duplicate_of": duplicate,
                "triage_status": triage,
                "review_required": True,
                "automated_approval": False,
            })
            counts["assets"] += 1
            counts["quarantined"] += int(triage == "QUARANTINED")
            counts["license_blocked"] += int(license_info["license_policy"] == "BLOCK_REDISTRIBUTION")
            counts["duplicates"] += int(duplicate is not None)
            out.write(json.dumps(result, ensure_ascii=False) + "\n")
    print("Audit summary: " + json.dumps(counts))
    print(f"Audit written to {REPORT}; imported code was not executed.")


if __name__ == "__main__":
    main()

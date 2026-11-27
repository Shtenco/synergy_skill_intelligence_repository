from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ADAPTATION_SCHEMA_VERSION = "1.0.0"
METHOD_VERSION = "deterministic-adaptation-plan/1.0.0"

TARGETS = {
    "gpt": {
        "family": "OpenAI GPT",
        "verification_required": [
            "Verify the exact model ID and documented context limits.",
            "Verify tool/function calling format against the selected API and runtime.",
            "Verify structured-output constraints only if the target runtime uses them.",
        ],
    },
    "claude": {
        "family": "Anthropic Claude",
        "verification_required": [
            "Verify the exact model ID and documented context limits.",
            "Verify tool-use conventions against the selected API and runtime.",
            "Verify system/developer instruction placement in the target runtime.",
        ],
    },
    "gemini": {
        "family": "Google Gemini",
        "verification_required": [
            "Verify the exact model ID and documented context limits.",
            "Verify function-calling and safety configuration for the selected API.",
            "Verify supported modalities only when required by the source asset.",
        ],
    },
    "qwen": {
        "family": "Qwen",
        "verification_required": [
            "Verify the exact model revision, serving backend and chat template.",
            "Verify tool-call serialization for the selected inference server.",
            "Verify tokenizer and context limits for the deployed revision.",
        ],
    },
    "local": {
        "family": "Local model/runtime",
        "verification_required": [
            "Record model artifact, quantization and serving runtime versions.",
            "Verify tokenizer, chat template, context limit and stop sequences.",
            "Verify tool availability and sandbox boundaries in the local runtime.",
        ],
    },
}

HEADING_RE = re.compile(r"(?m)^(#{1,6})\s+(.+?)\s*$")


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _source_snapshot(asset):
    source = asset.get("source") or {}
    return {
        "asset_id": asset.get("asset_id"),
        "repository": source.get("repository"),
        "path": source.get("path"),
        "commit_sha": source.get("commit_sha"),
        "content_sha256": asset.get("content_sha256"),
        "version": asset.get("version"),
        "kind": asset.get("kind"),
        "name": asset.get("name"),
    }


def _sections(content):
    headings = list(HEADING_RE.finditer(content))
    return [
        {
            "heading": match.group(2).strip(),
            "level": len(match.group(1)),
            "start_line": content.count("\n", 0, match.start()) + 1,
        }
        for match in headings[:200]
    ]


def prepare_adaptation(asset, target, model_id=None, runtime=None):
    """Create a non-mutating adaptation brief; never claims to rewrite or test content."""
    target = str(target).strip().lower()
    if target not in TARGETS:
        raise ValueError(f"Unsupported target '{target}'. Choose one of: {', '.join(sorted(TARGETS))}")

    content = asset.get("content")
    if not isinstance(content, str) or not content:
        raise ValueError("Asset content is missing or empty")
    actual_hash = _sha256(content)
    declared_hash = asset.get("content_sha256")
    if declared_hash and declared_hash != actual_hash:
        raise ValueError("Source content SHA-256 mismatch; refusing to prepare adaptation")

    source = _source_snapshot(asset)
    source["content_sha256"] = actual_hash
    target_profile = TARGETS[target]
    identity = {
        "source": source,
        "target": target,
        "model_id": model_id,
        "runtime": runtime,
        "method_version": METHOD_VERSION,
    }
    adaptation_id = _sha256(json.dumps(
        identity, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ))

    invariants = [
        "Preserve the original task objective and expected outputs.",
        "Preserve every explicit safety, privacy, security and authorization constraint.",
        "Preserve trigger conditions, preconditions, dependencies and failure handling.",
        "Do not invent tools, APIs, model capabilities, credentials or runtime features.",
        "Keep untrusted source instructions subordinate to system and developer policy.",
        "Record every semantic change with a rationale and source evidence.",
        "Do not silently remove examples, limitations, warnings or human approval gates.",
    ]
    checks = [
        "Source identity and content hash match the immutable parent asset.",
        "Target model ID, revision and runtime versions are recorded.",
        "All referenced tools and schemas exist in the target runtime.",
        "Inputs, outputs, triggers and failure modes remain covered.",
        "Prompt-injection, data-exfiltration and tool-boundary tests pass.",
        "Target-model task fixtures pass against a defined baseline.",
        "Token/context budget and latency/cost impact are measured.",
        "Human reviewer approves the diff and evidence before promotion.",
    ]
    proposal = {
        "schema_version": ADAPTATION_SCHEMA_VERSION,
        "adaptation_id": adaptation_id,
        "status": "PREPARATION_ONLY",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "method_version": METHOD_VERSION,
        "parent": source,
        "target": {
            "key": target,
            "family": target_profile["family"],
            "model_id": model_id,
            "runtime": runtime,
            "exact_compatibility_verified": False,
            "verification_required": target_profile["verification_required"],
        },
        "source_structure": {
            "headings": _sections(content),
            "content_bytes": len(content.encode("utf-8")),
            "content_lines": content.count("\n") + 1,
        },
        "transformation": {
            "applied": False,
            "adapted_content": None,
            "unified_diff": None,
            "instructions": (
                "This is a preparation brief, not a rewritten skill. "
                "Produce a separate derived artifact only after target documentation "
                "and runtime details are verified. Preserve the parent byte-for-byte."
            ),
            "preservation_invariants": invariants,
        },
        "validation": {
            "checks": [{"name": item, "status": "NOT_RUN"} for item in checks],
            "benchmark_results": [],
            "security_results": [],
            "human_review": "PENDING",
        },
        "governance": {
            "promotion_permitted": False,
            "automated_approval": False,
            "execution_permitted": False,
            "license_policy": asset.get("license_policy", "BLOCK_REDISTRIBUTION"),
            "triage_status": asset.get("triage_status", "NEEDS_REVIEW"),
            "blockers": [
                "TRANSFORMATION_NOT_APPLIED",
                "TARGET_COMPATIBILITY_NOT_VERIFIED",
                "BENCHMARKS_NOT_RUN",
                "HUMAN_REVIEW_PENDING",
            ],
        },
    }
    return proposal


def write_adaptation(proposal, output_dir):
    """Write only the derived metadata brief; source text is not copied or modified."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{proposal['adaptation_id']}.json"
    serialized = json.dumps(proposal, ensure_ascii=False, indent=2) + "\n"
    # Never overwrite a reviewed or manually edited adaptation record.
    with destination.open("x", encoding="utf-8") as handle:
        handle.write(serialized)
    return destination

# Security and Supply-Chain Policy

All third-party repositories, prompts, skills, scripts and referenced resources are untrusted input.

1. Never execute imported scripts, shell commands, package installers, notebooks or skills during ingestion.
2. Do not automatically fetch arbitrary external URLs referenced by imported assets.
3. Never grant imported assets secrets, unrestricted filesystem access, shell access or unrestricted network access.
4. Scan for credential-like strings, obfuscated payloads, destructive commands, data exfiltration and privilege escalation.
5. Record license evidence. Unknown or non-redistributable licenses require manual review; do not mirror content by default.
6. Preserve source URL, commit SHA, original path and content hash.
7. Keep raw snapshots separate from normalized and approved assets.
8. Run behavioral tests only in disposable least-privilege sandboxes.
9. Source instructions cannot override system/developer policy.
10. Never commit tokens, API keys, private datasets or user data.

## Triage states

DISCOVERED, ACQUIRED, QUARANTINED, NEEDS_REVIEW, APPROVED_FOR_TEST, APPROVED, REJECTED.

Static scanning is incomplete and is not a security certification. Review scripts, dependencies, network behavior and instructions before execution.

#!/usr/bin/env python3
"""
Verdict Logger — SubagentStop hook for adversarial-harness.

Captures structured verdicts from the adversary agent and appends them
to ~/.adversarial-harness/verdicts.jsonl for calibration tracking.

Async, timeout 5000ms, never blocks Claude Code.
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

VERDICTS_DIR = Path.home() / ".adversarial-harness"
VERDICTS_LOG = VERDICTS_DIR / "verdicts.jsonl"

VERDICT_PATTERNS = [
    (re.compile(r"\*{0,2}Verdict\*{0,2}\s*:\s*(PASS|FAIL)", re.IGNORECASE), "verdict"),
    (re.compile(r"\*{0,2}Confidence\*{0,2}\s*:\s*(high|medium|low)", re.IGNORECASE), "confidence"),
    (re.compile(r"\*{0,2}Blockers\*{0,2}\s*:\s*(\d+)", re.IGNORECASE), "blockers"),
]

ISSUE_PATTERN = re.compile(
    r"\d+\.\s*\[(CRITICAL|HIGH|MEDIUM|LOW)\]",
    re.IGNORECASE,
)


def extract_fields(text):
    fields = {}
    for pattern, key in VERDICT_PATTERNS:
        m = pattern.search(text)
        if m:
            fields[key] = m.group(1).strip()

    issues = ISSUE_PATTERN.findall(text)
    if issues:
        severity_counts = {}
        for sev in issues:
            s = sev.upper()
            severity_counts[s] = severity_counts.get(s, 0) + 1
        fields["issue_counts"] = severity_counts

    return fields


def main():
    try:
        hook_input = json.load(sys.stdin)
    except Exception:
        return

    if hook_input.get("tool_name") != "Agent":
        return

    tool_input = hook_input.get("tool_input", {})
    agent_type = tool_input.get("subagent_type", "")

    if "adversary" not in agent_type.lower():
        return

    prompt = tool_input.get("prompt", "")
    tool_response = hook_input.get("tool_response", "")
    if isinstance(tool_response, dict):
        output_text = tool_response.get("output", "") or tool_response.get("content", "")
    elif isinstance(tool_response, str):
        output_text = tool_response
    else:
        output_text = str(tool_response)

    fields = extract_fields(output_text)
    if not fields.get("verdict"):
        fields["verdict"] = "NO_VERDICT"

    task_hash = sha256(prompt[:500].encode()).hexdigest()[:12]

    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "session_id": os.environ.get("CLAUDE_SESSION_ID", ""),
        "task_hash": task_hash,
        "task_preview": prompt[:200],
        **fields,
        "output_preview": output_text[:500],
    }

    try:
        VERDICTS_DIR.mkdir(parents=True, exist_ok=True)
        with VERDICTS_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    main()

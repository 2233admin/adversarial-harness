#!/usr/bin/env python3
"""
Session Telemetry — Stop hook for adversarial-harness.

On session end, checks if any adversarial loops ran in this session
and prints a summary if so.
"""

import json
import os
import sys
from pathlib import Path

VERDICTS_LOG = Path.home() / ".adversarial-harness" / "verdicts.jsonl"


def main():
    try:
        json.load(sys.stdin)
    except Exception:
        pass

    session_id = os.environ.get("CLAUDE_SESSION_ID", "")
    if not session_id or not VERDICTS_LOG.exists():
        return

    session_records = []
    try:
        with VERDICTS_LOG.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                    if r.get("session_id") == session_id:
                        session_records.append(r)
                except Exception:
                    continue
    except Exception:
        return

    if not session_records:
        return

    passes = sum(1 for r in session_records if r.get("verdict", "").upper() == "PASS")
    fails = sum(1 for r in session_records if r.get("verdict", "").upper() == "FAIL")
    total = len(session_records)

    print(f"adversarial-harness: {total} evaluations this session ({passes} PASS, {fails} FAIL)")


if __name__ == "__main__":
    main()

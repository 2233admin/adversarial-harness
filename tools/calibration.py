#!/usr/bin/env python3
"""
Adversarial Harness Calibration Tool

Analyzes evaluator verdict history and tracks false positives
to improve adversary accuracy over time.

Usage:
  python calibration.py --report              # Last 30 days
  python calibration.py --report --days 7     # Last 7 days
  python calibration.py --mark-fp <timestamp> # Mark a verdict as false positive
  python calibration.py --stats               # Quick summary
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

VERDICTS_LOG = Path.home() / ".adversarial-harness" / "verdicts.jsonl"
FP_LOG = Path.home() / ".adversarial-harness" / "false-positives.jsonl"


def load_records(days):
    if not VERDICTS_LOG.exists():
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    records = []
    with VERDICTS_LOG.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                ts = datetime.fromisoformat(r["ts"])
                if ts >= cutoff:
                    records.append(r)
            except Exception:
                continue
    return records


def load_false_positives():
    if not FP_LOG.exists():
        return set()
    fps = set()
    with FP_LOG.open(encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line.strip())
                fps.add(r["verdict_ts"])
            except Exception:
                continue
    return fps


def mark_fp(ts):
    record = {
        "verdict_ts": ts,
        "marked_at": datetime.now(timezone.utc).isoformat(),
    }
    FP_LOG.parent.mkdir(parents=True, exist_ok=True)
    with FP_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    print(f"Marked verdict at {ts} as false positive.")
    print(f"Run --report to see updated calibration scores.")


def report(days):
    records = load_records(days)
    if not records:
        print(f"No adversary verdicts found in the last {days} days.")
        print(f"Verdicts log: {VERDICTS_LOG}")
        print(f"\nRun some /adversarial sessions to start collecting data.")
        return

    fps = load_false_positives()

    by_profile = defaultdict(lambda: {
        "total": 0, "pass": 0, "fail": 0, "fp": 0, "no_verdict": 0,
    })

    for r in records:
        task_preview = r.get("task_preview", "")
        profile = "unknown"
        for p in ["strict", "pedantic", "chaos", "mentor"]:
            if p in task_preview.lower():
                profile = p
                break

        by_profile[profile]["total"] += 1
        verdict = r.get("verdict", "").upper()

        if verdict == "PASS":
            by_profile[profile]["pass"] += 1
            if r.get("ts") in fps:
                by_profile[profile]["fp"] += 1
        elif verdict == "FAIL":
            by_profile[profile]["fail"] += 1
        elif verdict == "NO_VERDICT":
            by_profile[profile]["no_verdict"] += 1

    print()
    print(f"{'':─<60}")
    print(f"  Adversarial Harness — Calibration Report (last {days} days)")
    print(f"{'':─<60}")
    print()
    print(f"  {'Profile':<12} {'Total':>6} {'Pass':>6} {'Fail':>6} {'FP':>4} {'FP%':>6} {'Drift%':>7}")
    print(f"  {'─'*12} {'─'*6} {'─'*6} {'─'*6} {'─'*4} {'─'*6} {'─'*7}")

    for profile, s in sorted(by_profile.items()):
        fp_pct = (s["fp"] / s["pass"] * 100) if s["pass"] > 0 else 0
        drift_pct = (s["no_verdict"] / s["total"] * 100) if s["total"] > 0 else 0
        print(f"  {profile:<12} {s['total']:>6} {s['pass']:>6} {s['fail']:>6} {s['fp']:>4} {fp_pct:>5.1f}% {drift_pct:>6.1f}%")

    print()

    for profile, s in by_profile.items():
        fp_pct = (s["fp"] / s["pass"] * 100) if s["pass"] > 0 else 0
        drift_pct = (s["no_verdict"] / s["total"] * 100) if s["total"] > 0 else 0

        if fp_pct > 10:
            print(f"  [!] {profile}: {fp_pct:.0f}% false-positive rate — calibration needed")
            print(f"      Suggested patch for agents/adversary.md <Calibration_Note>:")
            print(f"      \"FP rate {fp_pct:.0f}% on {profile} profile. Increase scrutiny.")
            print(f"       Do not PASS unless ALL criteria have fresh evidence.\"")
            print()

        if drift_pct > 20:
            print(f"  [!] {profile}: {drift_pct:.0f}% unparseable verdicts — check output format")
            print()

    print(f"  Recent verdicts (last 5):")
    for r in records[-5:]:
        v = r.get("verdict", "?")
        c = r.get("confidence", "?")
        preview = r.get("task_preview", "")[:50]
        print(f"    {r['ts'][:19]}  {v:<6} {c:<6}  {preview}...")

    print()
    print(f"  Mark false positives:  python calibration.py --mark-fp <timestamp>")
    print(f"  Verdicts log:          {VERDICTS_LOG}")
    print()


def stats():
    records = load_records(30)
    if not records:
        print("No data yet. Run /adversarial to start.")
        return
    passes = sum(1 for r in records if r.get("verdict", "").upper() == "PASS")
    fails = sum(1 for r in records if r.get("verdict", "").upper() == "FAIL")
    print(f"Last 30 days: {len(records)} evaluations, {passes} PASS, {fails} FAIL")


def main():
    parser = argparse.ArgumentParser(
        description="Adversarial Harness Calibration Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--report", action="store_true", help="Show calibration report")
    parser.add_argument("--days", type=int, default=30, help="Report window (default: 30)")
    parser.add_argument("--mark-fp", metavar="TS", help="Mark a verdict timestamp as false positive")
    parser.add_argument("--stats", action="store_true", help="Quick summary")
    args = parser.parse_args()

    if args.mark_fp:
        mark_fp(args.mark_fp)
    elif args.report:
        report(args.days)
    elif args.stats:
        stats()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

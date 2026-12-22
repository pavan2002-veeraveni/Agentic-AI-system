"""Usage: python audit.py trace.json   (exit 0: score >= 60, 1: below, 2: unreadable)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from agentic_props import CHECKS, Trace, adaptivity


def load(path: str) -> Trace:
    data = json.loads(Path(path).read_text())
    if isinstance(data, dict):
        data = data.get("steps")
    if not isinstance(data, list) or not all(isinstance(s, dict) for s in data):
        raise ValueError("trace must be a list of step objects, or {'steps': [...]}")
    return data


def audit(path: str) -> int:
    trace = load(path)
    score = 0
    print(f"AUDIT {path}")
    for check in CHECKS:
        result = check(trace)
        score += 20 if result.passed else 0
        print(f"  {result.name:<14} {'PASS' if result.passed else 'FAIL':<5} {result.reason}")
    print(f"  {'AGENTIC SCORE':<14} {score}/100")
    bonus = adaptivity(trace)
    print(f"  {bonus.name:<14} {'PASS' if bonus.passed else 'FAIL':<5} {bonus.reason} (bonus)")
    return score


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        return 0 if audit(argv[1]) >= 60 else 1
    except (OSError, ValueError) as exc:
        print(f"cannot audit {argv[1]}: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

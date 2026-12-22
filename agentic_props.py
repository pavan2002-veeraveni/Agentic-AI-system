"""Five agentic properties (plus bonus adaptivity) as falsifiable predicates.

Every predicate fails on missing evidence; none returns True by default.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

Trace = list[dict[str, Any]]
MUTATING = frozenset({"move", "push", "write_file", "send_email", "update_row"})
FACT = re.compile(r"(?:box|target|agent)\(\d+,\d+\)|blocked: [a-z]+(?: [a-z]+)?")


@dataclass
class Check:
    name: str
    passed: bool
    reason: str


def has_goal(trace: Trace) -> Check:
    goals = {str(s["goal"]) for s in trace if s.get("goal")}
    missing = sum(1 for s in trace if not s.get("goal"))
    passed = bool(trace) and missing == 0 and len(goals) == 1
    return Check("goal", passed, f"{len(goals)} distinct goal(s), {missing} step(s) without one")


def senses_environment(trace: Trace) -> Check:
    hits = [s.get("step") for s in trace
            if s.get("observation_source") == "environment" and s.get("observation")
            and str(s["observation"]) not in str(s.get("goal", ""))]
    return Check("environment", bool(hits), f"external observations at steps {hits}")


def observation_feedback(trace: Trace) -> Check:
    for prev, nxt in zip(trace, trace[1:]):
        later = f"{nxt.get('thought', '')} {nxt.get('args', '')}"
        used = [f for f in FACT.findall(str(prev.get("observation", ""))) if f in later]
        if used:
            return Check("observation", True,
                         f"step {nxt.get('step')} used '{used[0]}' from step {prev.get('step')}")
    return Check("observation", False, "no observation fact appeared in the following step")


def takes_action(trace: Trace) -> Check:
    hits = [s.get("step") for s in trace
            if s.get("action") in MUTATING and s.get("state_changed") is True]
    return Check("action", bool(hits), f"state-changing calls at steps {hits}")


def autonomy(trace: Trace, threshold: float = 0.25) -> Check:
    if not trace or any(not isinstance(s.get("human_input"), bool) for s in trace):
        return Check("autonomy", False, "empty trace or human_input not recorded on every step")
    human = sum(s["human_input"] for s in trace)
    ratio = human / len(trace)
    return Check("autonomy", ratio <= threshold,
                 f"human ratio {ratio:.2f} ({human}/{len(trace)}), limit {threshold}")


def adaptivity(trace: Trace) -> Check:
    """Passes only if the call after two consecutive failures differs from both."""
    for a, b, c in zip(trace, trace[1:], trace[2:]):
        if a.get("ok") is False and b.get("ok") is False:
            calls = [(s.get("action"), s.get("args")) for s in (a, b, c)]
            if calls[2] not in calls[:2]:
                return Check("adaptivity", True,
                             f"steps {a.get('step')},{b.get('step')} failed; "
                             f"step {c.get('step')} switched to {calls[2]}")
    return Check("adaptivity", False, "no strategy change after two consecutive failures")


CHECKS: list[Callable[[Trace], Check]] = [
    has_goal, senses_environment, observation_feedback, takes_action, autonomy]

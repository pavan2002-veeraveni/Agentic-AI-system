"""Reason -> Act -> Observe loop with tool validation, an approval gate and tracing."""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from agentic_props import Trace
from gridworld import DIRECTIONS, Grid, load_scenario
from policies import LLMPolicy, PlannerPolicy, Policy

GOAL = "Reach the target tile."
WRITE_TOOLS = frozenset({"move", "push"})
MODES = ("supervised", "write_gated", "unattended")
Approver = Callable[[str, dict], bool]


@dataclass
class Result:
    trace: Trace
    solved: bool
    stop_reason: str
    human_seconds: float
    wall_seconds: float


def call_tool(grid: Grid, action: str, args: dict) -> tuple[str, bool]:
    """Validate and execute. Returns (observation, succeeded)."""
    if action == "look" and not args:
        return grid.look(), True
    if action in WRITE_TOOLS and set(args) == {"direction"} and args["direction"] in DIRECTIONS:
        text = getattr(grid, action)(args["direction"])
        return text, not text.startswith("blocked")
    return f"blocked: invalid call {action}", False


def run(grid: Grid, policy: Policy, mode: str = "unattended", approve: Approver | None = None,
        max_steps: int = 14, max_failures: int = 4, fail_moves: int = 0,
        broken: str | None = None) -> Result:
    """fail_moves: the first N moves fail (transient). broken: that direction always fails."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if mode != "unattended" and approve is None:
        raise ValueError("gated modes need an approver")
    trace: Trace = []
    human_seconds, streak, stop = 0.0, 0, "max_steps"
    started = time.perf_counter()
    while len(trace) < max_steps:
        decision = policy.decide(GOAL, trace)
        if decision.action == "finish":
            stop = "policy_finished"
            break
        gated = mode == "supervised" or (mode == "write_gated" and decision.action in WRITE_TOOLS)
        allowed = True
        if gated and approve is not None:
            asked = time.perf_counter()
            allowed = approve(decision.action, decision.args)
            human_seconds += time.perf_counter() - asked
        before = (grid.agent, frozenset(grid.boxes))
        if not allowed:
            text, ok, source = "blocked: denied by human", False, "gate"
        elif decision.action == "move" and (
                fail_moves > 0 or decision.args.get("direction") == broken):
            fail_moves -= 1
            text, ok, source = "blocked: tool fault", False, "environment"
        else:
            text, ok = call_tool(grid, decision.action, decision.args)
            source = "environment"
        trace.append({
            "step": len(trace) + 1, "goal": GOAL, "thought": decision.thought,
            "action": decision.action, "args": decision.args, "observation": text,
            "observation_source": source, "ok": ok,
            "state_changed": before != (grid.agent, frozenset(grid.boxes)),
            "human_input": gated, "tokens_in": decision.tokens_in,
            "tokens_out": decision.tokens_out})
        streak = 0 if ok else streak + 1
        if grid.solved:
            stop = "goal_reached"
            break
        if streak >= max_failures:
            stop = "repeated_failures"
            break
    return Result(trace, grid.solved, stop, human_seconds, time.perf_counter() - started)


def save(trace: Trace, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(trace, indent=2) + "\n")


def ask_human(action: str, args: dict) -> bool:
    return input(f"Approve {action} {args}? [y/N] ").strip().lower() == "y"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the gridworld agent.")
    parser.add_argument("--scenario", default="scenarios/default.json")
    parser.add_argument("--policy", choices=("planner", "llm"), default="planner")
    parser.add_argument("--mode", choices=MODES, default="unattended")
    parser.add_argument("--out", default="traces/run.json")
    args = parser.parse_args()
    policy: Policy = LLMPolicy() if args.policy == "llm" else PlannerPolicy()
    result = run(load_scenario(args.scenario), policy, args.mode, ask_human)
    save(result.trace, args.out)
    for s in result.trace:
        print(f"{s['step']:>2} {s['action']:<5} {s['args']} -> {s['observation'].splitlines()[-1]}")
    print(f"stop={result.stop_reason} steps={len(result.trace)} trace={args.out}")


if __name__ == "__main__":
    main()

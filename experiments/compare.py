"""Task 5: audit an agent, a plain chatbot and a fixed if/else workflow.

python -m experiments.compare
"""
from __future__ import annotations

from pathlib import Path

from agent import GOAL, run, save
from agentic_props import CHECKS, Trace
from gridworld import Grid, load_scenario, random_grid
from policies import PlannerPolicy


def chatbot() -> Trace:
    """Scripted two-turn chat: no tools, and a human must reply before each next turn."""
    replies = ["Try moving right four times, then down four times.",
               "If something is in the way, go around it."]
    return [{"step": i, "goal": GOAL, "thought": "Answer from the prompt.", "action": "respond",
             "args": {}, "observation": text, "observation_source": "model", "ok": True,
             "state_changed": False, "human_input": True} for i, text in enumerate(replies, 1)]


def workflow(grid: Grid, max_steps: int = 14) -> Trace:
    """Hard-coded rule: go right; if blocked or at the edge, go down."""
    trace: Trace = []
    last = "start"
    while len(trace) < max_steps and not grid.solved:
        if last.startswith("blocked") and trace[-1]["args"]["direction"] == "down":
            break
        direction = "down" if last.startswith("blocked") or grid.agent[0] == 4 else "right"
        before = grid.agent
        result = grid.move(direction)
        trace.append({"step": len(trace) + 1, "goal": GOAL,
                      "thought": f"Rule applied to last result: {last}", "action": "move",
                      "args": {"direction": direction}, "observation": result,
                      "observation_source": "environment",
                      "ok": not result.startswith("blocked"),
                      "state_changed": before != grid.agent, "human_input": False})
        last = result
    return trace


def main() -> None:
    default = "scenarios/default.json"
    traces = {"agent": run(load_scenario(default), PlannerPolicy()).trace,
              "workflow": workflow(load_scenario(default)), "chatbot": chatbot()}
    seeds = range(100)
    solved = {"agent": 0, "workflow": 0, "chatbot": 0}
    full_marks = 0
    for seed in seeds:
        solved["agent"] += run(random_grid(seed), PlannerPolicy()).solved
        grid = random_grid(seed)
        trace = workflow(grid)
        solved["workflow"] += grid.solved
        full_marks += all(check(trace).passed for check in CHECKS)
    lines = ["| Rank | System | Audit score | Solved, 100 seeded layouts |", "|---|---|---|---|"]
    for rank, (name, trace) in enumerate(traces.items(), 1):
        save(trace, f"traces/{name}.json")
        score = 20 * sum(check(trace).passed for check in CHECKS)
        lines.append(f"| {rank} | {name} | {score}/100 | {solved[name]} |")
    lines += ["", f"The workflow passes all five checks on {full_marks} of 100 seeded layouts."]
    Path("docs/comparison.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

"""Stretch task: 'move right' is permanently broken. python -m experiments.broken_tool"""
from __future__ import annotations

from agent import run, save
from agentic_props import adaptivity
from gridworld import load_scenario
from policies import PlannerPolicy


def main() -> None:
    result = run(load_scenario("scenarios/default.json"), PlannerPolicy(), broken="right")
    save(result.trace, "traces/broken_tool.json")
    print(adaptivity(result.trace))
    print(f"solved={result.solved} stop={result.stop_reason}")


if __name__ == "__main__":
    main()

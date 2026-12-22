"""Task 4: same goal at three autonomy settings, with an identical injected fault.

python -m experiments.autonomy_ladder            # approver is simulated (approves everything)
python -m experiments.autonomy_ladder --human    # you approve; human seconds are measured
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from agent import MODES, ask_human, run, save
from gridworld import random_grid
from policies import LLMPolicy, PlannerPolicy


def recoveries(trace: list[dict]) -> int:
    return sum(1 for a, b in zip(trace, trace[1:]) if not a["ok"] and b["ok"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--human", action="store_true")
    parser.add_argument("--policy", choices=("planner", "llm"), default="planner")
    parser.add_argument("--seeds", type=int, default=5)
    opts = parser.parse_args()
    price_in, price_out = os.getenv("PRICE_IN_PER_M"), os.getenv("PRICE_OUT_PER_M")
    rows = []
    for mode in MODES:
        results = []
        for seed in range(opts.seeds):
            policy = LLMPolicy() if opts.policy == "llm" else PlannerPolicy()
            approve = ask_human if opts.human else (lambda action, args: True)
            result = run(random_grid(seed), policy, mode, approve, fail_moves=2)
            results.append(result)
            save(result.trace, f"traces/ladder/{mode}_seed{seed}.json")
        steps = [s for r in results for s in r.trace]
        tokens_in = sum(s["tokens_in"] for s in steps)
        tokens_out = sum(s["tokens_out"] for s in steps)
        cost = None
        if opts.policy == "planner":
            cost = 0.0
        elif price_in and price_out:
            cost = (tokens_in * float(price_in) + tokens_out * float(price_out)) / 1e6
        rows.append({
            "setting": mode, "runs": len(results), "solved": sum(r.solved for r in results),
            "steps": len(steps), "confirmations": sum(s["human_input"] for s in steps),
            "wall_ms": round(1000 * sum(r.wall_seconds for r in results), 2),
            "tokens": tokens_in + tokens_out, "cost_usd": cost,
            "human_seconds": round(sum(r.human_seconds for r in results), 1)
            if opts.human else None,
            "errors": sum(not s["ok"] for s in steps),
            "blocked_writes": sum(s["observation_source"] == "gate"
                                  and s["action"] in {"move", "push"} for s in steps),
            "incidents": sum(s["observation"] == "blocked: tool fault" for s in steps),
            "recoveries": sum(recoveries(r.trace) for r in results)})
    keys = list(rows[0])
    table = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    table += ["| " + " | ".join("n/a" if r[k] is None else str(r[k]) for k in keys) + " |"
              for r in rows]
    Path("docs/ladder_results.md").write_text("\n".join(table) + "\n")
    Path("docs/ladder_results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print("\n".join(table))


if __name__ == "__main__":
    main()

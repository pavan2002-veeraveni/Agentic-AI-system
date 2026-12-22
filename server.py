"""Local web UI. Run: python server.py  then open http://127.0.0.1:8000"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from agent import MODES, run
from agentic_props import CHECKS, Trace, adaptivity
from experiments.compare import chatbot, workflow
from gridworld import Grid, load_scenario, random_grid
from policies import PlannerPolicy

ROOT = Path(__file__).parent
MAX_BODY = 200_000


class Pending(Exception):
    def __init__(self, action: str, args: dict) -> None:
        super().__init__(action)
        self.action, self.args_ = action, args


class Recorder(PlannerPolicy):
    """Keeps a handle on the live trace so a paused run can still be shown."""
    trace: Trace = []

    def decide(self, goal: str, history: Trace):
        self.trace = history
        return super().decide(goal, history)


def make_grid(scenario: str, seed: int) -> Grid:
    if scenario == "random":
        return random_grid(seed)
    if scenario not in {"default", "box_wall"}:
        raise ValueError("unknown scenario")
    return load_scenario(ROOT / "scenarios" / f"{scenario}.json")


def snapshot(grid: Grid) -> dict[str, Any]:
    return {"agent": grid.agent, "boxes": sorted(grid.boxes), "target": grid.target}


def frames(grid: Grid, trace: Trace) -> list[dict[str, Any]]:
    """Grid before the run and after each step, rebuilt from the trace."""
    result = [snapshot(grid)]
    for step in trace:
        if step["state_changed"]:
            getattr(grid, step["action"])(step["args"]["direction"])
        result.append(snapshot(grid))
    return result


def scorecard(trace: Trace) -> dict[str, Any]:
    checks = [asdict(check(trace)) for check in CHECKS]
    return {"checks": checks, "score": 20 * sum(c["passed"] for c in checks),
            "adaptivity": asdict(adaptivity(trace))}


def run_request(body: dict[str, Any]) -> dict[str, Any]:
    """Stateless approval: the run is replayed with the decisions collected so far."""
    scenario, seed = str(body.get("scenario", "default")), int(body.get("seed", 0))
    mode, fault = body.get("mode", "unattended"), body.get("fault", "none")
    if mode not in MODES or fault not in {"none", "transient", "broken_right"}:
        raise ValueError("unknown mode or fault")
    decisions = iter([bool(a) for a in body.get("approvals", [])])
    policy = Recorder()

    def approve(action: str, args: dict) -> bool:
        try:
            return next(decisions)
        except StopIteration:
            raise Pending(action, args) from None

    pending, stop, solved = None, None, False
    try:
        result = run(make_grid(scenario, seed), policy, mode, approve,
                     fail_moves=2 if fault == "transient" else 0,
                     broken="right" if fault == "broken_right" else None)
        trace, stop, solved = result.trace, result.stop_reason, result.solved
    except Pending as wait:
        trace, pending = policy.trace, {"action": wait.action, "args": wait.args_}
    return {"trace": trace, "frames": frames(make_grid(scenario, seed), trace),
            "pending": pending, "stop": stop, "solved": solved, **scorecard(trace)}


def compare_request() -> list[dict[str, Any]]:
    grid = load_scenario(ROOT / "scenarios" / "default.json")
    traces = {"agent": run(grid, PlannerPolicy()).trace,
              "workflow": workflow(load_scenario(ROOT / "scenarios" / "default.json")),
              "chatbot": chatbot()}
    return [{"name": name, **scorecard(trace)} for name, trace in traces.items()]


def audit_request(body: dict[str, Any]) -> dict[str, Any]:
    trace = body.get("trace")
    if isinstance(trace, dict):
        trace = trace.get("steps")
    if not isinstance(trace, list) or not all(isinstance(s, dict) for s in trace):
        raise ValueError("trace must be a list of step objects")
    return scorecard(trace)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, data: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local_request(self) -> bool:
        if os.getenv("VERCEL"):
            return True
        host = self.headers.get("Host", "").split(":")[0]
        return host in {"127.0.0.1", "localhost"}

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if not self.local_request():
            self.reply(HTTPStatus.FORBIDDEN, b"{}")
        elif path == "/":
            self.reply(200, (ROOT / "web" / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
        elif path == "/api/compare":
            self.reply(200, json.dumps(compare_request()).encode())
        else:
            self.reply(HTTPStatus.NOT_FOUND, b"{}")

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        routes = {"/api/run": run_request, "/api/audit": audit_request}
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip()
        if not self.local_request() or ctype != "application/json":
            self.reply(HTTPStatus.FORBIDDEN, b"{}")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY or path not in routes:
                raise ValueError("bad request")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("body must be an object")
            self.reply(200, json.dumps(routes[path](body)).encode())
        except (ValueError, TypeError, KeyError) as exc:
            self.reply(HTTPStatus.BAD_REQUEST, json.dumps({"error": str(exc)}).encode())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    print(f"Open http://127.0.0.1:{port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()

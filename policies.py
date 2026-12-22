"""A policy maps (goal, history) to one decision. History is the agent's only memory."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Protocol

from agentic_props import Trace
from gridworld import DIRECTIONS, Cell, shift


@dataclass
class Decision:
    thought: str
    action: str
    args: dict[str, Any] = field(default_factory=dict)
    tokens_in: int = 0
    tokens_out: int = 0


class Policy(Protocol):
    def decide(self, goal: str, history: Trace) -> Decision: ...


def cells(text: str, name: str) -> list[Cell]:
    return [(int(x), int(y)) for x, y in re.findall(rf"{name}\((\d+),(\d+)\)", text)]


def plan(start: Cell, target: Cell, boxes: set[Cell], banned: set[tuple[Cell, str]],
         limit: int = 50_000) -> tuple[str, str] | None:
    """Breadth-first search over (agent, boxes); returns the first (tool, direction)."""
    begin = (start, frozenset(boxes))
    queue: deque[tuple[tuple[Cell, frozenset[Cell]], tuple[str, str] | None]] = deque()
    queue.append((begin, None))
    seen = {begin}
    while queue and len(seen) < limit:
        (cell, layout), first = queue.popleft()
        if cell == target:
            return first
        for direction in DIRECTIONS:
            nxt = shift(cell, direction)
            if not all(0 <= v < 5 for v in nxt) or (cell, direction) in banned:
                continue
            tool, moved = "move", layout
            if nxt in layout:
                beyond = shift(nxt, direction)
                if (beyond in layout or beyond == target
                        or not all(0 <= v < 5 for v in beyond)):
                    continue
                tool, moved = "push", (layout - {nxt}) | {beyond}
            if (nxt, moved) not in seen:
                seen.add((nxt, moved))
                queue.append(((nxt, moved), first or (tool, direction)))
    return None


class PlannerPolicy:
    """Offline, deterministic decision maker. Rebuilds its beliefs from history each turn."""

    def decide(self, goal: str, history: Trace) -> Decision:
        looks = [i for i, s in enumerate(history) if s["action"] == "look" and s["ok"]]
        if not looks:
            return Decision("I do not know the layout yet, so I will look.", "look")
        last = history[-1]
        failed = [s for s in history if not s["ok"]]
        if not last["ok"]:
            # First failure: retry once in case it is transient.
            if len(history) < 2 or history[-2]["ok"]:
                return Decision(f"Got '{last['observation']}'. Retrying once.",
                                last["action"], last["args"])

        seen = str(history[looks[-1]]["observation"])
        position = cells(seen, "agent")[0]
        target = cells(seen, "target")[0]
        boxes = set(cells(seen, "box"))
        banned: set[tuple[Cell, str]] = set()
        fails: dict[tuple[Cell, str], int] = {}
        for index, s in enumerate(history[looks[-1] + 1:], looks[-1] + 1):
            direction = s["args"].get("direction", "")
            if s["action"] not in {"move", "push"}:
                continue
            if s["ok"]:
                nxt = shift(position, direction)
                if s["action"] == "push":
                    boxes.discard(nxt)
                    boxes.add(shift(nxt, direction))
                position = nxt
            else:
                key = (position, direction)
                fails[key] = fails.get(key, 0) + 1
                if fails[key] >= 2:
                    banned.add(key)

        step = plan(position, target, boxes, banned)
        if step is None:
            return Decision("No route remains with the tools that work.", "finish")
        tool, direction = step
        fact = f"target({target[0]},{target[1]})"
        near = [f"box({x},{y})" for x, y in sorted(boxes)]
        why = f"Heading for {fact}; avoiding {' '.join(near) or 'nothing'}."
        if failed and not last["ok"]:
            why = f"'{last['observation']}' twice; changing route toward {fact}."
        return Decision(why, tool, {"direction": direction})


SYSTEM = """You control an agent in a 5x5 grid. x grows rightward, y grows downward.
Tools: look {} ; move {"direction": up|down|left|right} ; push {"direction": ...} ; finish {}.
You know nothing about the layout until you call look.
Reply with JSON only: {"thought": "...", "action": "...", "args": {...}}.
In thought, quote the facts from the last observation that you relied on, e.g. box(2,2)."""


class LLMPolicy:
    """Any OpenAI-compatible chat endpoint, configured only through environment variables."""

    def __init__(self, timeout: float = 30.0, retries: int = 2) -> None:
        self.url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
        self.key = os.environ["LLM_API_KEY"]
        self.model = os.environ["LLM_MODEL"]
        self.timeout, self.retries = timeout, retries

    def _post(self, body: bytes) -> dict[str, Any]:
        request = urllib.request.Request(self.url, data=body, headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.load(response)
            except (urllib.error.URLError, TimeoutError):
                if attempt == self.retries:
                    raise
                time.sleep(2 ** attempt)
        raise RuntimeError("unreachable")

    def decide(self, goal: str, history: Trace) -> Decision:
        memory = [{k: s[k] for k in ("step", "action", "args", "observation")} for s in history]
        reply = self._post(json.dumps({"model": self.model, "temperature": 0, "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Goal: {goal}\nHistory: {json.dumps(memory)}"}]}).encode())
        usage = reply.get("usage", {})
        tokens = (usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
        try:
            text = reply["choices"][0]["message"]["content"]
            data = json.loads(text[text.index("{"): text.rindex("}") + 1])
            return Decision(str(data["thought"]), str(data["action"]),
                            dict(data.get("args") or {}), *tokens)
        except (KeyError, ValueError, TypeError, IndexError):
            return Decision("Model reply was not valid JSON.", "invalid", {}, *tokens)

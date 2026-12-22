"""5x5 gridworld. The agent learns the layout only through look()."""
from __future__ import annotations

import json
import random
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

Cell = tuple[int, int]
DIRECTIONS: dict[str, Cell] = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def shift(cell: Cell, direction: str) -> Cell:
    dx, dy = DIRECTIONS[direction]
    return cell[0] + dx, cell[1] + dy


@dataclass
class Grid:
    size: int = 5
    agent: Cell = (0, 0)
    boxes: set[Cell] = field(default_factory=lambda: {(2, 2), (3, 1)})
    target: Cell = (4, 4)
    steps: int = 0

    def inside(self, cell: Cell) -> bool:
        return 0 <= cell[0] < self.size and 0 <= cell[1] < self.size

    @property
    def solved(self) -> bool:
        return self.agent == self.target

    def look(self) -> str:
        rows = []
        for y in range(self.size):
            rows.append("".join(
                "A" if (x, y) == self.agent else "B" if (x, y) in self.boxes
                else "T" if (x, y) == self.target else "." for x in range(self.size)))
        facts = [f"agent({self.agent[0]},{self.agent[1]})",
                 f"target({self.target[0]},{self.target[1]})"]
        facts += [f"box({x},{y})" for x, y in sorted(self.boxes)]
        return "\n".join(rows) + "\n" + " ".join(facts)

    def move(self, direction: str) -> str:
        if direction not in DIRECTIONS:
            return f"invalid direction {direction}"
        cell = shift(self.agent, direction)
        if not self.inside(cell):
            return "blocked: wall"
        if cell in self.boxes:
            return "blocked: box"
        self.agent = cell
        self.steps += 1
        return f"moved {direction} to {self.agent}" + (" | GOAL REACHED" if self.solved else "")

    def push(self, direction: str) -> str:
        if direction not in DIRECTIONS:
            return f"invalid direction {direction}"
        box = shift(self.agent, direction)
        if box not in self.boxes:
            return "blocked: no box"
        beyond = shift(box, direction)
        if not self.inside(beyond) or beyond in self.boxes:
            return "blocked: cannot push"
        self.boxes.remove(box)
        self.boxes.add(beyond)
        self.agent = box
        self.steps += 1
        return f"pushed box to {beyond}" + (" | GOAL REACHED" if self.solved else "")


def reachable_without_push(grid: Grid) -> bool:
    queue, seen = deque([grid.agent]), {grid.agent}
    while queue:
        cell = queue.popleft()
        if cell == grid.target:
            return True
        for direction in DIRECTIONS:
            nxt = shift(cell, direction)
            if grid.inside(nxt) and nxt not in grid.boxes and nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return False


def random_grid(seed: int, boxes: int = 5) -> Grid:
    """Seeded, solvable layout: reproducible, but unknown to the policy."""
    rng = random.Random(seed)
    cells = [(x, y) for x in range(5) for y in range(5) if (x, y) not in {(0, 0), (4, 4)}]
    while True:
        grid = Grid(boxes=set(rng.sample(cells, boxes)))
        if reachable_without_push(grid):
            return grid


def load_scenario(path: str | Path) -> Grid:
    data = json.loads(Path(path).read_text())
    return Grid(agent=tuple(data["agent"]), target=tuple(data["target"]),
                boxes={tuple(b) for b in data["boxes"]})

import io
import json

import pytest

import audit
from agent import GOAL, run
from agentic_props import CHECKS, adaptivity
from experiments.compare import chatbot
from gridworld import Grid, load_scenario, random_grid
from policies import LLMPolicy, PlannerPolicy


def test_move_blocking_and_push():
    grid = Grid(agent=(0, 0), boxes={(1, 0)})
    assert grid.move("up") == "blocked: wall"
    assert grid.move("right") == "blocked: box"
    assert grid.push("down") == "blocked: no box"
    assert grid.push("right").startswith("pushed")
    assert grid.agent == (1, 0) and grid.boxes == {(2, 0)}


def test_default_run_reaches_target_under_15_steps():
    result = run(load_scenario("scenarios/default.json"), PlannerPolicy())
    assert result.solved and len(result.trace) < 15
    assert all(check(result.trace).passed for check in CHECKS)


def test_box_discovered_only_after_look():
    trace = run(load_scenario("scenarios/default.json"), PlannerPolicy()).trace
    assert "box(" not in GOAL + trace[0]["thought"]
    assert trace[0]["action"] == "look" and "box(2,2)" in trace[0]["observation"]


def test_wall_of_boxes_needs_a_push():
    result = run(load_scenario("scenarios/box_wall.json"), PlannerPolicy())
    assert result.solved and any(s["action"] == "push" for s in result.trace)


def test_unseen_layouts_are_solved():
    assert all(run(random_grid(seed), PlannerPolicy()).solved for seed in range(100))


def test_broken_tool_triggers_adaptivity():
    result = run(load_scenario("scenarios/default.json"), PlannerPolicy(), broken="right")
    assert adaptivity(result.trace).passed and not result.solved


def test_denied_writes_change_nothing_and_loop_stops():
    result = run(Grid(), PlannerPolicy(), "write_gated", lambda action, args: False)
    assert result.stop_reason in {"repeated_failures", "policy_finished"}
    assert not any(s["state_changed"] for s in result.trace)


def test_gated_mode_requires_approver():
    with pytest.raises(ValueError):
        run(Grid(), PlannerPolicy(), "supervised")


def test_audit_exit_codes(tmp_path):
    good, weak, junk = (tmp_path / n for n in ("good.json", "weak.json", "junk.json"))
    good.write_text(json.dumps(run(Grid(), PlannerPolicy()).trace))
    weak.write_text(json.dumps(chatbot()))
    junk.write_text("not json")
    codes = [audit.main(["audit.py", str(p)]) for p in (good, weak, junk)]
    assert codes == [0, 1, 2]


@pytest.mark.parametrize("content, action", [
    ('{"thought": "t", "action": "look", "args": {}}', "look"), ("nonsense", "invalid")])
def test_llm_reply_parsing_with_stubbed_network(monkeypatch, content, action):
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.setenv(name, "http://stub.invalid")
    body = json.dumps({"choices": [{"message": {"content": content}}],
                       "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.StringIO(body))
    decision = LLMPolicy().decide(GOAL, [])
    assert decision.action == action and decision.tokens_in == 5

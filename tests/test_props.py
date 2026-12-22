"""One passing and at least one failing trace for every predicate."""
import pytest

from agentic_props import (CHECKS, adaptivity, autonomy, has_goal, observation_feedback,
                           senses_environment, takes_action)


def step(n=1, **over):
    base = {"step": n, "goal": "g", "thought": "", "action": "look", "args": {},
            "observation": "box(2,2)", "observation_source": "environment", "ok": True,
            "state_changed": False, "human_input": False}
    return {**base, **over}


@pytest.mark.parametrize("check", CHECKS + [adaptivity])
def test_empty_trace_fails(check):
    assert not check([]).passed


def test_goal():
    assert has_goal([step(1), step(2)]).passed
    assert not has_goal([step(1), step(2, goal="other")]).passed
    assert not has_goal([step(1), step(2, goal=None)]).passed


def test_environment():
    assert senses_environment([step()]).passed
    assert not senses_environment([step(observation_source="model")]).passed


def test_observation_feedback():
    assert observation_feedback([step(1), step(2, thought="avoid box(2,2)")]).passed
    assert not observation_feedback([step(1), step(2, thought="go right")]).passed


def test_action():
    assert takes_action([step(action="push", state_changed=True)]).passed
    assert not takes_action([step(action="move", state_changed=False)]).passed


def test_autonomy():
    assert autonomy([step(n) for n in range(4)]).passed
    assert not autonomy([step(human_input=True)]).passed
    unlogged = step()
    del unlogged["human_input"]
    assert not autonomy([unlogged]).passed


def test_adaptivity():
    bad = {"action": "move", "args": {"direction": "right"}, "ok": False}
    other = {"action": "move", "args": {"direction": "down"}}
    assert adaptivity([step(1, **bad), step(2, **bad), step(3, **other)]).passed
    assert not adaptivity([step(1, **bad), step(2, **bad), step(3, **bad)]).passed
    assert not adaptivity([step(1, **bad), step(2), step(3, **other)]).passed

import pytest

from server import audit_request, run_request


def test_unattended_run_has_a_frame_per_step():
    out = run_request({})
    assert out["solved"] and out["score"] == 100
    assert len(out["frames"]) == len(out["trace"]) + 1
    assert list(out["frames"][-1]["agent"]) == [4, 4]


def test_gated_run_pauses_then_resumes():
    first = run_request({"mode": "write_gated"})
    assert first["pending"]["action"] == "move" and len(first["trace"]) == 1
    second = run_request({"mode": "write_gated", "approvals": [False]})
    assert second["trace"][1]["observation"] == "blocked: denied by human"
    done = run_request({"mode": "write_gated", "approvals": [True] * 20})
    assert done["solved"] and done["pending"] is None


@pytest.mark.parametrize("body", [{"mode": "x"}, {"scenario": "../etc"}, {"fault": "x"}])
def test_bad_input_is_rejected(body):
    with pytest.raises(ValueError):
        run_request(body)


def test_audit_rejects_non_traces():
    with pytest.raises(ValueError):
        audit_request({"trace": "nope"})

# Agentic audit

A 5x5 gridworld agent, five checks for agentic behaviour, and an audit tool that scores traces.

## Setup (Python 3.10+)

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q
```

## Web interface

```bash
python server.py
```

Open http://127.0.0.1:8000. It runs on your machine only and needs no extra packages.

## Run each task

| Task | Command |
|---|---|
| 1 Properties | `pytest tests/test_props.py` (note: `docs/predicates.md`) |
| 2 Environment | `python agent.py` |
| 3 Audit | `python audit.py traces/agent.json` |
| 4 Autonomy | `python -m experiments.autonomy_ladder --human` |
| 5 Comparison | `python -m experiments.compare` |
| Bonus | `python -m experiments.broken_tool` |

Without `--human`, task 4 uses a simulated approver and reports human time as n/a.
With `--human` it asks for 105 confirmations over 5 seeds; `--seeds 1` is shorter.

## LLM mode (optional)

Set `LLM_BASE_URL` (ending in `/v1` for OpenAI-style services), `LLM_API_KEY` and `LLM_MODEL`
in your shell, then add `--policy llm`. `PRICE_IN_PER_M` and `PRICE_OUT_PER_M` enable cost.
Never commit keys.

## Auditing other traces (such as Topic 1)

A trace is a JSON list of steps (or `{"steps": [...]}`) with the fields
`step, goal, thought, action, args, observation, observation_source, ok, state_changed, human_input`.
Rename your fields to match. Do not fill in evidence that was not recorded.

## Documents

`docs/`: predicate note, autonomy results and recommendation, comparison, demo outline, transcript.

## Reflection

The system has three separate parts: a gridworld that owns the state, a loop that records each step, and an auditor that reads only the recorded trace. Keeping the auditor independent meant I could score an agent, a fixed script and a plain chatbot with the exact same code and exit codes.

The agent's memory is the trace itself. On each turn the policy rebuilds its position, the box layout and any failed moves solely from earlier observations. It learns the layout only through `look()`. Guardrails include tool and argument validation, a 14-step cap, a stop after four consecutive failures and an optional human approval gate. The optional LLM mode adds request timeouts and retries around the API call.

One failure during development was especially useful. My first planner treated pushes as if boxes stayed in place after moving. On the box-wall scenario it kept pushing until no route to the target remained, and an automated test caught it. Searching over the combined agent and box positions fixed the bug and solved all 100 unseen random layouts.

The most important finding is that passing five trace checks does not prove a system is genuinely an agent. A two-rule workflow script passes all five checks on 63 of 100 seeded layouts, simply because reacting to a blocked move looks like using an observation. The observation check itself shows only that a fact was mentioned in the next step, not that it caused the decision. A stronger test would mutate one observation and check whether the chosen action changes.

The main limitation is that the default policy is a deterministic search planner, not a language model. I also ran one live OpenRouter test (`openai/gpt-4o-mini`, `traces/llm_agent.json`), which used 6,161 tokens, scored 80/100 (passing bonus adaptivity after two wall collisions), yet failed to solve in 14 steps. The human-timed autonomy ladder covers 1 seed. Next I would test stronger models, expand human-timed runs across more seeds, and audit the Topic 1 traces.

# Demo video outline (about 5 minutes)

1. `pytest -q`
2. `python agent.py` and `python agent.py --scenario scenarios/box_wall.json` (memory, tools, push)
3. `python agent.py --mode write_gated`, answer `n` once (guardrail)
4. `python -m experiments.broken_tool` (failure handling)
5. `python audit.py traces/agent.json`, then `traces/chatbot.json`, showing `echo $?`
6. `python -m experiments.autonomy_ladder` and `python -m experiments.compare`
7. State the limitations from the README reflection

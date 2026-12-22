# Why a good workflow can beat a weak agent

A workflow's behaviour is fixed, so it is cheap, fast, repeatable and easy to test, and it cannot invent a tool call. A weak agent adds model cost, delay and unpredictable failures without solving more cases. When the inputs are known and the steps rarely change, a well-built workflow with validation and retries is the better production choice. An agent earns its cost when situations vary enough that the rules cannot be listed in advance. Here the two-rule workflow solved 59 of 100 layouts and the planning agent 100, but that workflow is deliberately simple. A workflow running the same search as the planner would match it, because the offline planner is itself deterministic code.

## Trace citations

- Agent, `traces/agent.json`: step 1 reads `box(2,2)` from `look`; step 2 cites `target(4,4)` in its thought; step 9 reaches the goal.
- Workflow, `traces/workflow.json`: steps 1-4 move right and steps 5-8 move down with no `look` call. No observation fact is reused, so that check fails.
- Chatbot, `traces/chatbot.json`: steps 1-2 are `respond` with source `model`, no state change, and a human reply needed each time.

The workflow's score depends on the layout. When it gets blocked and reacts, it passes all five checks, which happens on 63 of 100 seeded layouts. The five properties therefore do not separate an agent from a reactive script.

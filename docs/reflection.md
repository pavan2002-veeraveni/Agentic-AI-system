# Reflection

The system has three separate parts: a gridworld that owns the state, a loop that records each step, and an auditor that reads only the recorded trace. Keeping the auditor independent meant I could score an agent, a fixed script and a plain chatbot with the exact same code and exit codes.

The agent's memory is the trace itself. On each turn the policy rebuilds its position, the box layout and any failed moves solely from earlier observations. It learns the layout only through `look()`. Guardrails include tool and argument validation, a 14-step cap, a stop after four consecutive failures and an optional human approval gate. The optional LLM mode adds request timeouts and retries around the API call.

One failure during development was especially useful. My first planner treated pushes as if boxes stayed in place after moving. On the box-wall scenario it kept pushing until no route to the target remained, and an automated test caught it. Searching over the combined agent and box positions fixed the bug and solved all 100 unseen random layouts.

The most important finding is that passing five trace checks does not prove a system is genuinely an agent. A two-rule workflow script passes all five checks on 63 of 100 seeded layouts, simply because reacting to a blocked move looks like using an observation. The observation check itself shows only that a fact was mentioned in the next step, not that it caused the decision. A stronger test would mutate one observation and check whether the chosen action changes.

The main limitation is that the default policy is a deterministic search planner, not a language model. I also ran one live OpenRouter test (`openai/gpt-4o-mini`, `traces/llm_agent.json`), which used 6,161 tokens, scored 80/100 (passing bonus adaptivity after two wall collisions), yet failed to solve in 14 steps. The human-timed autonomy ladder covers 1 seed. Next I would test stronger models, expand human-timed runs across more seeds, and audit the Topic 1 traces.

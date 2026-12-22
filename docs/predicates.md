# Why each predicate can be proven wrong

| Predicate | Passes when | Fails when | Known weakness |
|---|---|---|---|
| Goal | Every step carries the same goal | A step lacks it or it changes | Does not show the agent pursues it |
| Environment | A step has a non-empty observation from the environment, not contained in the goal | All text comes from the model or prompt | Trusts the logger's `observation_source` |
| Observation | A fact from step n appears in step n+1's thought or args | No fact is reused | Shows citation, not causation |
| Action | A mutating tool changed state | Only reads, or every write was blocked | Trusts the logger's `state_changed` |
| Autonomy | Human ratio is at most 0.25 | Ratio is higher, or the trace is empty or unlogged | Says nothing about decision quality |
| Adaptivity (bonus) | After two failures in a row, the next call differs from both | The same call repeats, or no such failures occur | Any different call counts, even a poor one |

`human_input` is true when a person had to act for the run to continue.

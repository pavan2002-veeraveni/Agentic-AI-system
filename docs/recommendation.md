# Recommendation

I would ship the **unattended** setting for this gridworld, with the 14-step cap, the four-failure stop, tool validation and full tracing kept enabled.

In a live human-timed run (`--human --seeds 1`, two injected move faults), **unattended** solved the layout in 11 steps and **4.65 ms** with 0 confirmations, 2 errors and 1 recovery. **Supervised** also solved it in 11 steps (2 errors, 1 recovery) but required 11 confirmations and **23.3 seconds** of human time (~5,000× slower). **Write-gated** required 13 confirmations (**18.0 seconds**), blocked 4 denied writes, produced 6 errors and 2 recoveries, and hit the 14-step cap unsolved. Write-gating saves almost no effort here because nearly every action is a mutating move, and both gated settings fail the 0.25 autonomy threshold.

The risk I accept by shipping unattended is that a bad move or irreversible push executes before anyone inspects it. In a tight layout, one wrong push can make the target unreachable. That risk is acceptable here because the gridworld is a local, zero-cost sandbox that can be reset immediately. Note that this human-timed evidence covers only 1 seed with the deterministic planner (0 tokens, \$0.00).

I would not carry this choice into production systems such as email, payments or database writes. There, irreversible actions should require explicit approval until logged error rates justify relaxing the gate.

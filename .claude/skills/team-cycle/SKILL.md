---
name: team-cycle
description: One autonomous team cycle for scheduled runs. Check the tracker, stop early when nothing changed, otherwise plan and work tasks. Use as the prompt of a scheduled task or /loop.
---

# Team cycle

Act as the lead agent for this whole run.

1. Load tracker-protocol to know the tracker and its mapping.
2. Quick check, read-only: list objectives, tasks and comments changed in the
   last 4 hours, ignoring comments that start with a role prefix. Also list
   open key results with no open tasks. The tracker mapping says when a key
   result is open.
3. If nothing changed, no team task is open and every open key result has
   open tasks, reply "No changes" and stop. Do not load other skills.
4. If an objective or key result changed, or an open key result has no open
   tasks, run team-plan.
5. Run team-inbox.
6. Reply with one line per task touched: key, owner, new status.

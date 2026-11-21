---
name: team-inbox
description: Work the open tracker tasks of the project. Use when the user runs /team-inbox or from team-cycle.
---

# Team inbox

1. Load tracker-protocol to know the tracker and its mapping.
2. List open tasks with an owner label or no label, plus tasks where the
   board commented after the last team comment.
3. Take at most 3 tasks per run, highest priority first. Work them in
   parallel only when they change different files; otherwise one after
   another.
4. For each task, delegate to the teammate named by its label, with the task
   key, goal and acceptance criteria.
5. Make sure each touched task has a role-prefixed comment and the right
   status.

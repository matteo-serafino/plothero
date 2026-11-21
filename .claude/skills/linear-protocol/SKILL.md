---
name: linear-protocol
description: How objectives, key results and tasks map to Linear. Load through tracker-protocol when the project's tracker is linear.
---

# Linear mapping

- Objective: a Linear project in the team, objective in the description.
- Key result: a line in a `Milestones` section of the project description,
  `KR1: <metric> from <baseline> to <target>`. The board writes these lines
  from any device; the Lead mirrors each one as a project milestone.
- Milestone sync, before planning:
  - For each line without a milestone named `KR<n> ...`, create one: name
    `KR<n> <short metric>`, the full line as description, no target date.
  - If a line changed, update its milestone's description to match. The
    description wins over the milestone.
  - Never delete a milestone. If a line is removed, comment on the project
    with `needs-board` and stop planning that key result.
  - If milestones cannot be created, add a `kr-<n>` label to the tasks
    instead and say so in the plan comment.
- Open and done: key results have no dates; the team works them as soon as
  possible. A key result is open until the board appends `[done]` to its
  line.
- Task: an issue in the project, linked to the key result's milestone.
- States: Backlog, Todo, In Progress, In Review, Done, Canceled.
- Changes since a time: issues, projects and comments updated after it.

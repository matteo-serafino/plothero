---
name: tracker-protocol
description: Common rules for how the team uses the project's issue tracker, and which tracker it is. Load before reading or writing the tracker.
---

# Tracker protocol

1. Read the "Team tracker" section of the project's `CLAUDE.md`.
2. If `Tracker: linear`, load the linear-protocol skill. If `Tracker: jira`,
   load the jira-protocol skill. If the section is missing or names another
   tracker, stop and ask the board in chat.
3. Work only in the team or project named there.

Rules for every tracker:

- Three levels: objective, key result, task. Only the board writes or
  changes objectives and key results; the Lead writes tasks. Mirroring the
  board's key results where the tracker mapping asks for it does not count
  as a change.
- Owner labels: `team-lead`, `team-pm`, `team-engineer`, `team-developer`,
  `team-qa`. A task without an owner label belongs to the lead.
- `needs-board` marks a question for the board; `blocked` marks work that
  cannot continue.
- Status follows the categories to do, in progress, in review, done. Only
  the board moves a task to done, except a non-critical code task whose
  pull request the engineer merged (git-protocol): the Lead moves it.
- `critical` marks a code change the board reviews and merges.
- Start every comment with the role in brackets, for example `[QA]`.
- Keep comments short: what was done, evidence or link, next step.
- Never delete tasks or comments.

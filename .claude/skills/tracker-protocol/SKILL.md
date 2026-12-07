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
  `team-qa`, `team-designer`, `team-marketing`, `team-scientist`. A task
  without an owner label belongs to the lead.
- `needs-board` marks a question for the board; `blocked` marks work that
  cannot continue.
- Status follows the categories to do, in progress, in review, done. Only
  the board moves a task to done, except a non-critical code task whose
  pull request the engineer merged (git-protocol): the Lead moves it.
- `critical` marks a code change the board reviews and merges.
- Start every comment with the role in brackets, for example `[QA]`.
- Keep comments short: what was done, evidence or link, next step.
- Never delete tasks or comments.

Memory:

- Before starting a task, read your notes in
  `.claude/agent-memory/<your role>/MEMORY.md` if it exists. Check a note
  against what you see; if it is wrong, say so in your comment.
- When you learn something the next run would need and the tracker and the
  code will not show (a tested rule, a trap, a board preference), end your
  comment with a `Learned:` line: what, and how you know it.
- Do not edit memory files during a cycle. The team-dream skill curates them.

# Team memory

One folder per role, each with a `MEMORY.md`:
`.claude/agent-memory/<role>/MEMORY.md`. It holds what a role learned in
earlier runs that the tracker and the code do not show: tested rules, traps,
the board's preferences, and the reasons behind decisions.

- **Read:** each teammate reads its own file before starting a task
  (tracker-protocol).
- **Capture:** during a cycle nobody edits these files. A teammate ends its
  task comment with a `Learned:` line instead, so the tracker is the record.
- **Curate:** the weekly team-dream skill checks the `Learned:` lines and the
  existing notes against the tracker and the code, then rewrites the files in
  one pull request. Files under `.claude/` are critical, so the board merges
  it.

Each note is one line or a short bullet: the rule, the evidence (task key or
pull request) and the date. Keep each `MEMORY.md` under 100 lines. Do not
store task status or anything else the tracker or the code already shows: it
goes stale.

The path matches Claude Code's `memory: project` subagent field, so the team
can switch to it once its behavior in worktrees, cloud runs and the main
session is confirmed.

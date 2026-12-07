---
name: jira-protocol
description: How objectives, key results and tasks map to Jira. Load through tracker-protocol when the project's tracker is jira.
---

# Jira mapping

- Objective: an epic in the project, objective in the description.
- Key result: a line in the epic description,
  `KR1: <metric> from <baseline> to <target>`.
- Open and done: key results have no dates; the team works them as soon as
  possible. A key result is open until the board appends `[done]` to its
  line.
- Task: a Task or Story whose parent is the epic, with a `kr-<n>` label for
  the key result it serves.
- Status: workflows differ between projects. Use the status categories and
  the transitions the issue offers; when there is no review status, keep the
  task in progress with a `[QA]` request.
- Useful JQL:
  - open objectives: `project = <KEY> AND issuetype = Epic AND statusCategory != Done`
  - open team tasks: `project = <KEY> AND labels in (team-lead, team-pm, team-engineer, team-developer, team-qa, team-designer, team-marketing, team-scientist) AND statusCategory != Done ORDER BY priority DESC`
  - recent changes: `project = <KEY> AND updated >= -4h`
- Never edit issues outside the project.

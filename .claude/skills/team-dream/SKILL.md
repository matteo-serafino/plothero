---
name: team-dream
description: Weekly memory review. Collect what the team learned from the tracker, check it and the existing notes against the tracker and the code, and have the engineer rewrite the role memory files in one pull request. Use when the user runs /team-dream or from a weekly scheduled task.
---

# Team dream

Act as the lead agent. You do not edit files: the engineer does.

1. Load tracker-protocol to know the tracker and its mapping.
2. Collect the last 7 days from the tracker: every `Learned:` line, board
   comments, tasks reopened or failed in QA, and merged pull requests.
   If there is nothing new and no note looks stale, reply "No memory changes"
   and stop.
3. Read every `.claude/agent-memory/<role>/MEMORY.md`. For each role, decide:
   - **Add** a `Learned:` line when the evidence confirms it, or when it is
     clearly worth keeping and is marked unconfirmed.
   - **Fix** a note that the tracker or the code now contradicts.
   - **Delete** a note that is stale, duplicated, or only repeats what the
     tracker or the code shows.
   - **Merge** duplicates into one note.
4. Create one task for the engineer, titled "Memory review <YYYY-MM-DD>",
   label `critical`. List the changes per role file, each with its evidence
   (task key or pull request). Acceptance criteria:
   - each note gives the rule, the evidence and the date;
   - each file stays under 100 lines and holds only its own role's notes;
   - no task status or other state the tracker already shows.
5. The engineer follows git-protocol: one branch, one pull request, then
   `needs-board`. The board merges it.
6. Reply with one line per role file: notes added, fixed, deleted.

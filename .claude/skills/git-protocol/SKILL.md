---
name: git-protocol
description: Ground rules for code changes, branches, worktrees, commits and pull requests. Load before changing, reviewing or testing code in the project repository.
---

# Git protocol

1. Read the "Team git" section of the project's `CLAUDE.md`. If it is
   missing, use the defaults below and say so in the task comment.
2. Read the project's own `CLAUDE.md`, `AGENTS.md` and contributing docs.
   Their conventions win over this skill.

## Branches and worktrees

- One task, one branch, one worktree. Name the branch with Conventional
  Branch: `<type>/<KEY>-<n>-<slug>`, lowercase, words joined by hyphens.
  Types: `feat`, `fix`, `hotfix`, `chore`. Example: `feat/CB-12-login-form`.
- Branch from the base branch (default `main`). Never commit or push to the
  base branch.
- Work only inside the task's worktree. When a task comes back from review,
  reuse its branch.
- When `Pull requests: no`, skip branches and pull requests: commit on the
  base branch, one task at a time.

## Commits

- Conventional Commits with the task key, for example
  `feat(auth): add login form (CB-12)`.
- Small logical commits. Never skip hooks with `--no-verify`.
- Never commit secrets, `.env` files or credentials.
- Before review, rebase on the base branch and run the test command. Never
  force-push a branch another teammate is working on.

## Critical changes

A change is critical when it:

- adds, removes or upgrades a dependency;
- touches CI, deploy, infrastructure, secrets or the `.claude/` team files;
- changes a database schema, migrates or deletes data;
- touches authentication, permissions, payments or a public API;
- or the engineer judges it risky.

Before starting a critical change, comment the approach. Add the `critical`
label to the task as soon as the change is known to be critical.

## Pull requests

- The teammate who made the change (developer, designer, marketing or
  scientist) opens one pull request per task, titled like its main commit,
  linking the task, with what changed and how to verify it.
- The engineer reviews the diff; QA tests the pull request's head.
- Not critical: after QA passes and the engineer approves, the engineer
  merges with the configured method (default squash) and deletes the
  branch. The Lead moves the task to done.
- Critical: after QA passes and the engineer approves, add `needs-board`.
  Only the board merges it and moves the task to done.

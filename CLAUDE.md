@AGENTS.md

## Team tracker
Tracker: linear
Linear team key: AGT

## Team git
Base branch: main
Pull requests: yes
Merge method: squash
Test command: maturin develop && pytest && ruff check
Worktree setup: each worktree needs its own `.venv` (`python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`); the main checkout's editable install points at the main checkout's code.

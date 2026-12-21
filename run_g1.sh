#!/bin/zsh
# One command for English + Hindi (auto = follows the language you speak). Say "speak Hindi" / "speak English" to lock a language, which is more accurate.
cd "$(dirname "$0")" && .venv/bin/python demos/05_offline_assistant.py --lang auto --mic MacBook --barge-in --echo-cancel --anyone "$@"

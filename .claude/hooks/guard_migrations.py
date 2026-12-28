"""PreToolUse hook: existing migrations are locked; new ones may be created.

Based on "Claude Code - the practical guide", chapter 11, example 2.
Written in Python instead of bash + jq so it also runs on Windows.
"""
import json
import os
import sys

data = json.load(sys.stdin)
path = (data.get("tool_input") or {}).get("file_path") or ""
norm = path.replace("\\", "/")

if "/database/migrations/" in norm and os.path.exists(path):
    print(
        f"{os.path.basename(path)} is an existing migration and is locked: it may already "
        "have run in Supabase. Add a new file with the next number instead.",
        file=sys.stderr,
    )
    sys.exit(2)  # 2 = block; exit 1 would NOT block
sys.exit(0)

#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    echo "Install Python 3.10 or newer, then reopen Finance Planner."
    read -r _answer
    exit 1
fi
exec python3 planner_ui/app.py

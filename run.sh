#!/bin/sh
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python_exec=python3
if [ -x "$project_dir/.venv/bin/python" ]; then
    python_exec="$project_dir/.venv/bin/python"
fi
exec "$python_exec" -X utf8 "$project_dir/src/main.py" "$@"

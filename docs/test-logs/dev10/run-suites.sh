#!/bin/bash
cd "$1" || exit 1
export PYTHONPATH="$PWD:$PWD/tests"
export PYTHONDONTWRITEBYTECODE=1
find tests -name 'test_*.py' -printf '%f\n' | sort | xargs -P 5 -I '{}' bash -c 'python -m unittest discover -s tests -p "$1" -v > "$2/${1%.py}.log" 2>&1; echo "$1:$?"' _ '{}' "$2"

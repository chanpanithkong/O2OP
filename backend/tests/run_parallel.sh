#!/usr/bin/env bash
# Runs each test file in its own process with its own temporary database. Usage (from backend/): bash tests/run_parallel.sh
export PYTHONUTF8=1
py=.venv/Scripts/python
[ -x "$py" ] || py=.venv/bin/python
logs=$(mktemp -d)
pids=()
names=()
for f in tests/test_*.py; do
  n=$(basename "$f" .py)
  "$py" -m pytest -q --tb=short -W ignore "$f" "$@" >"$logs/$n.log" 2>&1 &
  pids+=($!)
  names+=("$n")
done
bad=0
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then
    echo "ok    ${names[$i]}: $(tail -1 "$logs/${names[$i]}.log")"
  else
    bad=1
    echo "FAIL  ${names[$i]}"
    cat "$logs/${names[$i]}.log"
  fi
done
rm -r "$logs"
exit $bad

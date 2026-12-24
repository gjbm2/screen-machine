#!/bin/bash
# One slot of the builders' queue, kept while I have jobs: runs q/*.job (one command line each) in turn, output to q/<name>.out; ends after 150 s idle.
Q=/tmp/claude-1000/s/509632751876/scratchpad/turtle/q
idle=0
while [ $idle -lt 150 ]; do
  j=$(ls $Q/*.job 2>/dev/null | head -1)
  if [ -n "$j" ]; then
    idle=0; n=${j%.job}
    mv "$j" "$n.run"
    bash "$n.run" > "$n.out" 2>&1
    echo "[exit $?]" >> "$n.out"
    mv "$n.run" "$n.done"
  else
    sleep 1; idle=$((idle+1))
  fi
done

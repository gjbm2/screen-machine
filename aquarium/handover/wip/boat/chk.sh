#!/bin/bash
# run a short check in the clip's place: never more than one process of mine while a screen is live
A=$(cut -d" " -f1 /tmp/claude-1000/s/275215689325/scratchpad/boat2/pids)
trap 'kill -CONT $A 2>/dev/null' EXIT
kill -STOP $A 2>/dev/null
/tmp/claude-1000/s/275215689325/scratchpad/boat2/go.sh "$@"

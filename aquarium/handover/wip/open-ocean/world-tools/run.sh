#!/bin/bash
# run.sh OUT cmd...: in a builders' slot
o=$1; shift
cd ~/dev/screen-machine; aquarium/tools/builder_cpu.sh env PYTHONPATH=.:/tmp/claude-1000/s/881950641706/scratchpad/ocean-world "$@" > /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/$o 2>&1

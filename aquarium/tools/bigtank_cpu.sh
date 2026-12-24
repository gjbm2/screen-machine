#!/bin/bash
# The big tank's processor jobs: the machine's shared slots (builder_cpu.sh), all six of them.
#   bigtank_cpu.sh python -m ...     bigtank_cpu.sh --sim python -m ...     (the same now: one job, one slot, one thread, cores 14-19, niced)
BUILDER_SLOTS="6 5 1 2 3 4" exec "$(dirname "$0")/builder_cpu.sh" "$@"

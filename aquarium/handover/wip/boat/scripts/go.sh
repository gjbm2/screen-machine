#!/bin/bash
# everything of mine through the shared builders' wrapper, from my own folder
exec /home/gjbm2/dev/screen-machine/aquarium/tools/builder_cpu.sh bash -c 'cd /tmp/claude-1000/s/275215689325/scratchpad/boatgo/w && exec python "$@"' _ "$@"

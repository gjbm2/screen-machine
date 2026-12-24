#!/bin/bash
exec /tmp/claude-1000/s/275215689325/scratchpad/schools2/go.sh -m pytest -q -s -p no:cacheprovider --tb=short "$@"

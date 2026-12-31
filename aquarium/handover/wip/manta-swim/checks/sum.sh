D=/tmp/claude-1000/s/509632751876/scratchpad/manta
for f in "$@"; do echo "== $f"; grep -E "^(manta|nearest|tank|sweeps|wall rule|Trace|[A-Z][a-z]+Error)|^   sweep by" $D/$f | sed 's/, manta.-blacktip.*//' | cut -c1-300; done

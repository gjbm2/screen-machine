S=/tmp/claude-1000/s/881950641706/scratchpad/ocean-world; n=$2; for i in $(seq 17); do [ "$(wc -l < $S/$1)" -ge "$n" ] && break; sleep 10; done; tail -n +${3:-1} $S/$1; date +%H:%M

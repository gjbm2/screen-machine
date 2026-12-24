#!/bin/bash
# the big tank's whole test set, in independent groups side by side, each in a CPU slot
cd /home/gjbm2/dev/screen-machine; D=/tmp/claude-1000/s/509632751876/scratchpad/tests; mkdir -p $D; T=aquarium/service/tests
go() { n=$1; shift; ( s=$(date +%s); env BUILDER_SLOTS="7 6 5 1 2 3 4" aquarium/tools/builder_cpu.sh python -m pytest -q -p no:cacheprovider --tb=line "$@" > $D/$n.txt 2>&1; echo "$n: $(( $(date +%s) - s )) s  $(tail -1 $D/$n.txt)" ) & }
go tank $T/test_bigtank.py -k "nothing_through or every_event or message_and or quat or cast_and or no_school_row"
go school $T/test_bigtank.py -k "school and not no_school_row"
go swim $T/test_swim.py -k "not turtle and not tank_holds"
go swimtank $T/test_swim.py -k "tank_holds and not turtle"
go turtle $T/test_swim.py -k "turtle"
go schoolswim $T/test_bigtank_school_swim.py
wait; grep -h "^FAILED\|^E  \|Error:" $D/*.txt | cut -c1-260 | sort -u

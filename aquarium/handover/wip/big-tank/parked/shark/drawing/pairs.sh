S=/tmp/claude-1000/s/509632751876/scratchpad; R=/mnt/c/Users/Greg/sm-aquarium/renders/unreal; O="/mnt/c/Users/Greg/Pictures/Big tank"; T=$S/realref/sandtiger; B=$S/realref/blacktip
p() { ~/.venvs/sm-aquarium/bin/python $S/realtools/pair.py "$O/Real or engine 6 - $1.jpg" "$2" "$3"; }
p sandtiger-1m $T/056.jpg $R/r6_st_one/0000.png@0.10,0.30,0.56,0.70
p sandtiger-side $T/015.jpg $R/r6_st_side/0000.png@0.0,0.30,1.0,0.94
p sandtiger-5m $T/015.jpg $R/r6_five/0000.png@0.0,0.26,0.36,0.54
p sandtiger-teeth $T/045.jpg $R/r6_st_head/0000.png
p blacktip-1m $B/004.jpg $R/r6_bt_one/0000.png@0.22,0.34,0.56,0.66
p blacktip-side $B/010.jpg $R/r6_bt_side/0000.png@0.0,0.2,1.0,0.94
p blacktip-5m $B/010.jpg $R/r6_five/0000.png@0.28,0.54,0.56,0.78

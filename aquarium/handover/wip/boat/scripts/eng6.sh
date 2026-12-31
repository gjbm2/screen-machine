cd /tmp/claude-1000/s/275215689325/scratchpad/boatgo
unreal/session.sh /tmp/claude-1000/s/275215689325/scratchpad/boatgo/run import "materials water,sun,boat,instances" level > session5.log 2>&1
grep -q "SESSION DONE 0" session5.log || { echo "session failed"; tail -8 session5.log; exit 1; }
unreal/swap.sh save new
unreal/engine.sh /tmp/claude-1000/s/275215689325/scratchpad/boatgo/run /tmp/claude-1000/s/275215689325/scratchpad/boatgo/visit.pkl clip5 win=devtest-l from=3 secs=29 w=2560 h=1440 res=0.5 > clip5.log 2>&1
tail -2 clip5.log | cut -c1-700; echo ENG6 DONE

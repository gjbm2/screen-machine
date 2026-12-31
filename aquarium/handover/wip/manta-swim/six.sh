# six.sh name : seeds 5 to 10 with everybody on their own bodies
cd /home/gjbm2/dev/screen-machine; for s in 9 5 8 6 10 7; do (nohup sh /tmp/claude-1000/s/509632751876/scratchpad/manta/bg8.sh $1_$s $s >/dev/null 2>&1 &); sleep .3; done

cd /home/gjbm2/dev/screen-machine
for m in a b c d; do for s in south north; do python -m aquarium.tools.open_ocean_engine look $m /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/look2_$m$s.png --screen $s-screen; done; done
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/sheet.py /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/looks2.jpg 2 960 /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/look2_{a,b,c,d}{south,north}.png

cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
printf "file '%s'\n" $D/f2_a.mp4 $D/f2_b.mp4 $D/f2_c.mp4 > $D/f2.txt
ffmpeg -v error -y -f concat -safe 0 -i $D/f2.txt -c copy $D/turtle2.mp4 && ffprobe -v error -show_entries format=duration -of csv=p=0 $D/turtle2.mp4
for k in 1 2 3 4 5 6 7 8; do :; done
ffmpeg -v error -y -i $D/turtle2.mp4 -vf "select='eq(n\,90)+eq(n\,225)+eq(n\,1020)+eq(n\,1110)+eq(n\,1740)+eq(n\,1965)+eq(n\,1995)+eq(n\,2130)',scale=960:-1,tile=2x4" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_sheet.jpg && ls -la $D/turtle2_sheet.jpg
PYTHONPATH=. python $D/cost2.py
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py -k turtle 2>&1 | tail -3
PYTHONPATH=.:$D python -u $D/tank4.py 540 5 astest | tail -12

D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
ffmpeg -v error -y -f concat -safe 0 -i $D/f2.txt -c copy $D/turtle2.mp4 && ffprobe -v error -show_entries format=duration -of csv=p=0 $D/turtle2.mp4
ffmpeg -v error -y -i $D/turtle2.mp4 -vf "select='eq(n\,90)+eq(n\,225)+eq(n\,1020)+eq(n\,1110)+eq(n\,1740)+eq(n\,1965)+eq(n\,1986)+eq(n\,2130)',scale=960:-1,tile=2x4" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_sheet.jpg && ls -la $D/turtle2_sheet.jpg
ffmpeg -v error -y -i $D/turtle2.mp4 -vf "select='between(n\,1950\,2010)*not(mod(n\,6))',crop=1280:540:0:540,scale=640:-1,tile=2x5" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_breath.jpg
ffmpeg -v error -y -i $D/turtle2.mp4 -vf "select='between(n\,60\,330)*not(mod(n\,30))',crop=1280:540:0:540,scale=640:-1,tile=2x5" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_start.jpg
ffmpeg -v error -y -i $D/turtle2.mp4 -vf "select='between(n\,960\,1230)*not(mod(n\,30))',crop=1280:540:0:0,scale=640:-1,tile=2x5" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_glass.jpg

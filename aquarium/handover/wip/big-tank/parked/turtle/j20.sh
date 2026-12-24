D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
printf "file '%s'\n" $D/f2_a.mp4 $D/f2_b.mp4 $D/f2_c.mp4 > $D/f2.txt
ffmpeg -v error -y -f concat -safe 0 -i $D/f2.txt -c copy $D/turtle2.mp4 && ffprobe -v error -show_entries format=duration -of csv=p=0 $D/turtle2.mp4
ffmpeg -v error -y -threads 1 -i $D/turtle2.mp4 -vf "select='eq(n\,90)+eq(n\,225)+eq(n\,1020)+eq(n\,1110)+eq(n\,1950)+eq(n\,2235)+eq(n\,2256)+eq(n\,2400)',scale=960:-1,tile=2x4" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_sheet.jpg
ffmpeg -v error -y -threads 1 -i $D/turtle2.mp4 -vf "select='between(n\,2214\,2286)*not(mod(n\,8))',crop=1280:540:0:540,scale=640:-1,tile=2x5" -vsync 0 -frames:v 1 -q:v 3 $D/turtle2_breath.jpg
echo sheets done

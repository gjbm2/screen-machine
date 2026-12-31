D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
printf "file '%s'\n" $D/f3_a.mp4 $D/f3_b.mp4 $D/f3_c.mp4 $D/f3_d.mp4 > $D/f3.txt
ffmpeg -v error -y -f concat -safe 0 -i $D/f3.txt -c copy $D/turtle3.mp4 && ffprobe -v error -show_entries format=duration -of csv=p=0 $D/turtle3.mp4
# 28 s breath, 38 s glass, 30 s to the sand, 16 s off it
ffmpeg -v error -y -threads 1 -i $D/turtle3.mp4 -vf "select='eq(n\,240)+eq(n\,390)+eq(n\,570)+eq(n\,1140)+eq(n\,1500)+eq(n\,1890)+eq(n\,2370)+eq(n\,2820)+eq(n\,3060)+eq(n\,3240)',scale=960:-1,tile=2x5" -vsync 0 -frames:v 1 -q:v 3 $D/turtle3_sheet.jpg
echo joined

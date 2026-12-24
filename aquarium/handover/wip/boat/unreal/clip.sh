# clip.sh NAME : out/NAME.h265 + .times -> mp4 at 60 fps with the true times, and stills
G=/tmp/claude-1000/s/275215689325/scratchpad/boatgo; O=/mnt/c/Users/Greg/sm-aquarium/unreal/AquariumBoat/out; N=$1; M=$G/mv/$N; mkdir -p $M; rm -f $M/*.png
cp $O/$N.h265 $M/v.h265; python - <<P
import json
d=json.load(open('$O/$N.times')); t=d['t']; g=[b-a for a,b in zip(t,t[1:])]; print('frames',len(t),'before it plays',d['skip'],'; seconds %.1f'%(t[-1]-t[0]),'; gaps over 50 ms:',[(round(a,1),round(x,2)) for a,x in zip(t,g) if x>.05][:20])
open('$M/pts.txt','w').write('# timestamp format v2\n'+'\n'.join('%.3f'%(1000*(x-t[0])) for x in t)); open('$M/skip','w').write(str(d['skip'])); open('$M/rate','w').write('%.2f'%((len(t)-1)/(t[-1]-t[0]))); W=[float(x) for x in '${2:-0.5,3.5,4,4.5,5,5.5,6,6.5,7,8,9,10,12,14,17,21,26}'.split(',')]; open('$M/sel','w').write('+'.join('eq(n\\,%d)'%min(range(len(t)),key=lambda i:abs(t[i]-t[0]-s)) for s in W))
P
S=$(cat $M/skip); R=$(cat $M/rate)
ffmpeg -v error -y -r 60 -i $M/v.h265 -vf "select=gte(n\,$S),setpts=N/$R/TB" -r $R -c:v libx264 -crf 14 -preset veryfast -threads 2 -pix_fmt yuv420p $M/$N.mp4; ls -la $M/$N.mp4
ffmpeg -v error -y -i $M/$N.mp4 -vf "select='$(cat $M/sel)'" -fps_mode passthrough $M/f%02d.png; echo CLIP DONE

#!/bin/bash
# the still's pair; run through aquarium/tools/builder_cpu.sh
export PYTHONDONTWRITEBYTECODE=1
H=$(dirname "$0"); W=/mnt/c/Users/Greg/sm-aquarium; R=$W/assets/open-ocean-hdr/raw; O=$W/renders/clips/hdr
python $H/art.py $W/assets/open-ocean-hdr/art.jpg $R/art --frames 60 || exit 1
S=$(python -c "import json;d=json.load(open('$R/art.json'))[0];print(d['size'],round(d['peak']),round(d['fall']))"); set -- $S
# one second, then the same second again up to 13: a still has nothing to decide between
python $H/encode.py hdr $O/art-hdr.1s.mp4 $R/art.hdr.yuv --size $1 --cll $2,$3 --crf 14 && python $H/encode.py sdr $O/art-sdr.1s.mp4 $R/art.sdr.yuv --size $1 --crf 14 || exit 1
for k in hdr sdr; do ffmpeg -v error -y -stream_loop 12 -i $O/art-$k.1s.mp4 -c copy -tag:v hvc1 -movflags +faststart+write_colr $O/art-$k.mp4 && rm $O/art-$k.1s.mp4; done
rm $R/art.*.yuv

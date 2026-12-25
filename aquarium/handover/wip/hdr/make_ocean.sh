#!/bin/bash
# the ocean's pair from the rendered frames; run through aquarium/tools/builder_cpu.sh. $1: where stills and numbers go
export PYTHONDONTWRITEBYTECODE=1
H=$(dirname "$0"); W=/mnt/c/Users/Greg/sm-aquarium; R=$W/assets/open-ocean-hdr/raw; O=$W/renders/clips/hdr; F=$W/renders/unreal/hdr_film; T=$1; mkdir -p $R
if [ ! -f $R/ocean.json ]; then python $H/grade.py $F $R/ocean --png 0,240,420,600,839 || exit 1; fi
C=$(python -c "import json;d=json.load(open('$R/ocean.json'));print('%d,%d'%(round(max(f['peak'] for f in d)),round(max(f['fall'] for f in d))))")
echo "maxcll,maxfall $C"
rm -f $O/ocean-*.mp4
[ -f $O/ocean-sdr.mp4 ] || python $H/encode.py sdr $R/ocean-sdr.mp4 $R/ocean.sdr.yuv --size 2560x1440 || exit 1
[ -f $R/ocean-sdr.mp4 ] && mv $R/ocean-sdr.mp4 $O/
python $H/encode.py hdr $R/ocean-hdr.mp4 $R/ocean.hdr.yuv --size 2560x1440 --cll $C && mv $R/ocean-hdr.mp4 $O/ && echo oceandone

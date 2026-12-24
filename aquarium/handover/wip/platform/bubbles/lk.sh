# lk.sh NAME MOMENT crop
cd /home/gjbm2/dev/screen-machine; D=/tmp/claude-1000/s/881950641706/scratchpad/bub
PYTHONPATH=. OMP_NUM_THREADS=1 nice ~/.venvs/sm-aquarium/bin/python $D/try.py $1 $2 1920 2>&1 | tail -3
ffmpeg -v error -y -i $D/$1.jpg -vf "crop=$3,scale=1200:-1" $D/$1c.jpg

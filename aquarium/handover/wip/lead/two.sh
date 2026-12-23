# two.sh PROJECT NAME : two views at 2560x1440 through the stand-in service on the P4000
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=$PWD OMP_NUM_THREADS=1
curl -s 127.0.0.1:8702/api/state | grep -E -q "\"screen\": \"(north|south)-screen\", \"state\": \"live\"" && { echo "a TV is live"; exit 3; }
echo "== $2 ($1)"; date; nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader
( for i in $(seq 200); do nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits; sleep 1; done > /tmp/claude-1000/s/275215689325/scratchpad/mem_$2.txt ) & M=$!
taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python /tmp/claude-1000/s/275215689325/scratchpad/two.py --engine $1 --port 18733 --views 2 --w 2560 --h 1440 --resolution 0.6 --seconds 45 --animals 200 --extra=-graphicsadapter=1 --extra=-NoLiveCoding $EX
kill $M; sort -n /tmp/claude-1000/s/275215689325/scratchpad/mem_$2.txt | tail -1


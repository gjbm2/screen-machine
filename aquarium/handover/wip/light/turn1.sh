# turn1.sh NAME SCREEN: the three hours to look at. Run from the repo root under the lock.
export PYTHONPATH=$PWD SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1
for v in 0.3 0.0 0.45; do
  curl -s 127.0.0.1:8702/api/state | grep -q '"\(north\|south\)-screen"' && { echo "a TV is live, not rendered"; exit 9; }
  taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -u -m aquarium.tools.day_stills $v --name $1 --screen $2 --size 1920x1080 --no-fish --warmup 30 || exit 1
done

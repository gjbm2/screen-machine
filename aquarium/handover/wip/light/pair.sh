# pair.sh RUNS.txt: the shadow test, one line of arguments a run. Run from the repo root under the lock.
export PYTHONPATH=$PWD SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1
while read -r line; do
  curl -s 127.0.0.1:8702/api/state | grep -q '"\(north\|south\)-screen"' && { echo "a TV is live, not rendered"; exit 9; }
  echo "== $line"; taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/light/shadow.py $line < /dev/null || { echo "error exit $?"; exit 1; }
done < "$1"

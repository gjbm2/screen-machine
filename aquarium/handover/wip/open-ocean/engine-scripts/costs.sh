for i in 1 2 3; do for w in live second; do
 if [ $w = live ]; then cd /home/gjbm2/dev/screen-machine; else cd /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/tree; fi
 echo "$w $(PYTHONPATH=$PWD python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_scenes.py -k 'open-ocean and cost' 2>&1 | grep -o 'middle.*worst [0-9.]*')"
done; done

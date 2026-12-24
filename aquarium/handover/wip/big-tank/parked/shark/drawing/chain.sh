cd /home/gjbm2/dev/screen-machine
while pgrep -f "[b]igtank_export_shark blacktip mesh" >/dev/null; do sleep 3; done
grep -q "SM_BigTankBlacktip.glb" /tmp/claude-1000/s/509632751876/scratchpad/shape/mesh_bt.log || { echo "mesh failed"; exit 1; }
timeout 3000 aquarium/tools/bigtank_cpu.sh bash -c 'python -m aquarium.tools.bigtank_export_shark sandtiger blacktip spec && python -m aquarium.tools.bigtank_shark_check move compile'
echo chain-done $?

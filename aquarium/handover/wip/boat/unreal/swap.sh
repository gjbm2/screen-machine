#!/bin/bash
# The assets of the reef without the boat (old) or with it (new) into AquariumBoat/Content; no engine of that project may run.
#   ./swap.sh old|new        ./swap.sh save new     (after a session.sh: today's assets become the new set)
B=/mnt/c/Users/Greg/sm-aquarium/unreal; K=$B/AquariumBoat/keep; L=$K/newfiles.txt; C=$B/AquariumBoat/Content
[ "$1" = save ] && { rsync -a --files-from="$L" "$C/" "$K/new/"; echo "saved $(find "$K/new" -type f | wc -l)"; exit; }
[ -d "$K/$1" ] || { echo "old or new"; exit 2; }
rsync -a --checksum "$K/$1/" "$C/" && echo "$1 in place: $(find "$K/$1" -type f | wc -l) files"

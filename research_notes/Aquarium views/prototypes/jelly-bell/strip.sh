#!/bin/bash
# strip.sh FILM OUT.jpg START STEP_FPS COLS ROWS WIDTH: frames of a film side by side
ffmpeg -v error -y -threads 1 -ss "$3" -i "$1" -vf "fps=$4,scale=$7:-1,tile=$5x$6" -frames:v 1 -q:v 5 "$2"

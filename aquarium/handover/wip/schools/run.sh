#!/bin/bash
# run.sh ROOT script.py args...   ROOT = the tree whose aquarium/ package is to be measured (the repo, or a patched copy of it)
here=$(cd "$(dirname "$0")" && pwd); root=$1; script=$2; shift 2
SM_DEPLOYMENT=${SM_DEPLOYMENT:?set it} OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=$root:$here:${REPO:-$root} \
  exec nice -n 19 taskset -c "${CORE:-0}" ~/.venvs/sm-aquarium/bin/python "$here/$script" "$@"

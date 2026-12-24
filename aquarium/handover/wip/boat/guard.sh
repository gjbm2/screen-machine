#!/bin/bash
# one process while a screen is live, two otherwise. $1: the pid of my second renderer
while kill -0 $1 2>/dev/null; do
  if curl -s -m 5 127.0.0.1:8702/api/state | grep -q '"state": "live"'; then { kill -0 $(cut -d" " -f1 ../pids) 2>/dev/null && kill -STOP $1 || kill -CONT $1; }; else kill -CONT $1; fi; sleep 15
done

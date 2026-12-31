# Is a TV's picture smooth, and if not, where does it stop being so

Written 26 Dec for the open ocean stutter. All of it only reads, except `put.sh`.

1. `export KIOSK_SSH="-o HostKeyAlias=<the name in known_hosts> <user>@<the kiosk's WIRED address>"` (its Wi-Fi takes seconds to answer).
2. The two pages' debug ports, as local 19222 (north) and 19223 (south):
   `ssh -N -f $KIOSK_SSH -L 19222:127.0.0.1:9222 -L 19223:127.0.0.1:9223`. Stop it by its pid afterwards.

- `put.sh NORTH SOUTH`: a live scene's name, `art`, or `-` to leave a screen alone.
- `cond.sh NAME [secs]`: frames really shown on each TV (Chrome's own presentation times), how often one came late, the graphics chip's load and clock.
- `trace.py OUT SECS`, then `read.py OUT`: both players' buffers, the link in 100 ms windows, the renderer and the aquarium, on one clock.

The page's own frame callbacks merge when the page is busy: they count too few. Believe `cond.sh`.

"""The live runner's own child loop on the big tank's world, for N seconds: real time, its messages read and its reports printed. No devices."""
import json, struct, subprocess, sys, time
if len(sys.argv) > 1 and sys.argv[1] == "child":
    from aquarium.service.world import runner
    sys.argv = ["runner", "--scene", "/mnt/c/Users/Greg/sm-aquarium/unreal/Live_a/scene", "--seed", "1", "--t0", str(runner.raw_clock()), "--world", __import__("os").environ.get("WORLD", "scratch_world:World")]
    runner.child_main()
else:
    secs = float(sys.argv[1]); t = time.time()
    c = subprocess.Popen([sys.executable, __file__, "child"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    F = struct.Struct("<IB"); n = 0; size = set(); rep = None; first = None
    while time.time() - t < secs:
        h = c.stdout.read(F.size)
        if len(h) < F.size: print("child ended", c.poll()); break
        ln, kind = F.unpack(h); body = c.stdout.read(ln)
        if kind == 0:
            n += 1; size.add(ln); first = first or time.time() - t
        else:
            rep = json.loads(body)
    c.stdin.close(); c.wait(timeout=5)
    print("first message after %.1f s; %d messages in %.0f s (%.1f a second), sizes %s" % (first, n, secs - first, n / (secs - first), sorted(size)))
    print("last report:", {k: rep[k] for k in rep if k in ("tick", "late", "p50_ms", "p99_ms", "max_ms")})

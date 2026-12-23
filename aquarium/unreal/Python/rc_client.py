"""Runs under Windows Python: send one Python command to the running Unreal session (the Python plugin's remote
execution, on this machine only) and print its result as JSON.

    python rc_client.py <engine Content/Python dir> <file holding the command> [seconds to wait for the session]

Other engines on this project (a live run, a bench) answer too: the session is the one started with session.log.
"""
import json
import sys
import time

sys.path.insert(0, sys.argv[1])
import remote_execution as rx  # noqa: E402

code = open(sys.argv[2], encoding="utf-8").read()
wait = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
cfg = rx.RemoteExecutionConfig()
cfg.multicast_bind_address = "127.0.0.1"
cfg.multicast_ttl = 0
r = rx.RemoteExecution(cfg)
r.start()
t0 = time.time()
tried = set()
result = {"success": False, "no_session": True}
try:
    while "no_session" in result and time.time() - t0 < wait:
        for node in [n["node_id"] for n in r.remote_nodes if n["node_id"] not in tried]:
            tried.add(node)
            try:
                r.open_command_connection(node)
                who = r.run_command("__import__('unreal').SystemLibrary.get_command_line()", exec_mode=rx.MODE_EVAL_STATEMENT)
                if "session.log" in str(who.get("result")):
                    result = r.run_command(code, unattended=True, exec_mode=rx.MODE_EXEC_FILE)
                    break
            except RuntimeError:                      # an engine that is just going away
                pass
            r.close_command_connection()
        time.sleep(0.1)
finally:
    r.stop()
print(json.dumps(result))
sys.exit(2 if "no_session" in result else 0)

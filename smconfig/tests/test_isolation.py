"""No test can reach the house, and outside a test only a real service can (smconfig/isolate.py, smconfig/devices.py).

Every address here is the real thing on purpose: if the barrier were down, these would be the tests to notice, and all
they do is open a connection or read a name; none sends a command.
"""
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

import smconfig
from smconfig import devices, isolate

REPO = Path(__file__).resolve().parents[2]
LAN = ["192.168.1.205", "192.168.1.1", "10.0.0.1", "172.28.240.1"]


def test_this_process_is_cut_off():
    assert isolate.isolated()
    assert [n for _, n in socket.if_nameindex() if not n.startswith(("lo", "tunl", "sit", "gre", "erspan", "ip"))] == []


@pytest.mark.parametrize("host", LAN + ["1.1.1.1"])
def test_no_address_outside_answers(host):
    with pytest.raises(OSError):
        socket.create_connection((host, 80), 2)


@pytest.mark.parametrize("to", ["255.255.255.255", "192.168.1.255", "239.255.255.250", "192.168.1.205"])
def test_no_packet_leaves(to):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        with pytest.raises(OSError):
            s.sendto(b"", (to, 9))


def test_the_live_services_ports_are_not_there():
    for name, port in smconfig.deployment().ports.items():
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", port), 2).close()


def test_a_test_may_still_serve_itself():
    with socket.create_server(("127.0.0.1", 0)) as s, socket.create_connection(s.getsockname(), 2):
        pass


def test_children_in_any_language_are_cut_off_too():
    r = subprocess.run(["bash", "-c", "exec 3<>/dev/tcp/192.168.1.205/8080"], capture_output=True)
    assert r.returncode
    r = subprocess.run([sys.executable, "-I", "-S", "-c", "import socket; socket.create_connection(('127.0.0.1', %d), 2)"
                        % smconfig.port("room")], capture_output=True, env={})
    assert r.returncode


def test_secrets_and_live_state_are_empty():
    assert not smconfig.SECRETS_DIR.exists() or list(smconfig.SECRETS_DIR.iterdir()) == []
    assert not smconfig.STATE_DIR.exists() or list(smconfig.STATE_DIR.iterdir()) == []


@pytest.mark.parametrize("d", isolate.READ_ONLY)
def test_what_the_live_services_reload_cannot_be_written(d):
    if not (REPO / d).is_dir():
        pytest.skip(f"no {d}/ here")
    with pytest.raises(OSError):
        (REPO / d / "written-by-a-test").write_text("x")


@pytest.mark.parametrize("d", isolate.READ_ONLY_OUTSIDE)
def test_his_own_data_and_the_windows_disks_cannot_be_written(d):
    d = Path(d).expanduser()
    if not d.is_dir():
        pytest.skip(f"no {d} here")
    with pytest.raises(OSError):
        (d / "written-by-a-test").write_text("x")


def test_no_key_and_no_open_connection_to_the_tv_box():
    assert not Path("~/.ssh").expanduser().is_dir() or list(Path("~/.ssh").expanduser().iterdir()) == []
    for f in isolate.BLANK:
        assert not Path(f).exists() or os.path.samefile(f, "/dev/null")


def test_a_live_service_cannot_be_signalled():
    with pytest.raises(devices.RealDeviceRefused):
        os.kill(1, 15)                                   # init: another's, like every live service
    mine = subprocess.Popen(["sleep", "30"])
    mine.terminate()
    assert mine.wait(10) == -15


def test_importing_the_app_does_not_start_the_schedules():
    t = (REPO / "app.py").read_text()
    i = t.index("initialize_schedulers_from_disk()")
    assert 'if __name__ != "__main__":' in t[i - 400:i]


@pytest.mark.skipif(not Path("/mnt/c/Windows/System32/cmd.exe").exists(), reason="not WSL")
def test_windows_cannot_be_asked_to_do_it():
    try:
        r = subprocess.run(["/mnt/c/Windows/System32/cmd.exe", "/c", "echo reached"], capture_output=True, timeout=15)
    except OSError:
        return
    assert b"reached" not in r.stdout


def test_live_screen_sessions_cannot_be_seen():
    r = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
    assert "sm-room" not in r.stdout and "flask" not in r.stdout


@pytest.mark.skipif(os.environ.get("SM_GPU_TESTS") == "1", reason="a GPU was asked for")
def test_no_gpu():
    for g in isolate.GPUS:
        assert not os.path.exists(g) or os.path.samefile(g, "/dev/null")


def test_a_test_cannot_call_itself_a_real_service(monkeypatch):
    monkeypatch.setenv(devices.ENV, "room_service")
    devices.real("room_service")
    assert not devices.allowed()


def test_outside_a_test_only_a_real_service_reaches_the_house(monkeypatch):
    """The addresses devices.py turns away (asked, not connected to)."""
    room = smconfig.port("room")
    monkeypatch.setattr(devices, "_hosts", frozenset({"our.house"}))       # .env is blank in a test
    for a in [("192.168.1.73", 80), ("192.168.1.255", 6454), ("239.255.255.250", 1900), ("255.255.255.255", 9),
              ("127.0.0.1", room), ("localhost", room), ("our.house", 443), ("::1", room, 0, 0), ("fe80::1%eth0", 80, 0, 2)]:
        assert devices._refused(a), a
    for a in [("1.1.1.1", 443), ("127.0.0.1", 45678), "/tmp/x.sock", None, (0, 0)]:
        assert not devices._refused(a), a


def test_a_plain_script_is_refused_and_a_service_is_not():
    code = """
import os, socket, sys
sys.path.insert(0, %r)
import smconfig, smconfig.isolate as i, smconfig.devices as d
i.isolated = lambda: False                       # as outside a test (it still is in one, so nothing can leave)
if len(sys.argv) > 1: d.real("me")
try: socket.create_connection(("192.168.1.205", 80), 2)
except d.RealDeviceRefused: print("refused")
except OSError: print("tried")
try: __import__("subprocess").run(["ssh", "-V"], capture_output=True); print("ssh ran")
except d.RealDeviceRefused: print("no ssh")
""" % str(REPO)
    run = lambda *a: subprocess.run([sys.executable, "-c", code, *a], capture_output=True, text=True).stdout.split("\n")[:2]
    assert (run(), run("service")) == (["refused", "no ssh"], ["tried", "ssh ran"])


def test_every_suite_starts_with_the_barrier():
    """A folder with its own pytest config doesn't load the root conftest.py, so it must cut itself off."""
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=REPO, capture_output=True, text=True).stdout
    anchors = {REPO}
    for f in out.splitlines():
        p = REPO / f
        if p.name == "pytest.ini" or (p.name == "pyproject.toml" and "[tool.pytest" in p.read_text()):
            anchors.add(p.parent)
    for a in anchors:
        found = [c for c in (a / "conftest.py", a / "tests" / "conftest.py") if c.exists()]
        assert found and any("_isolate.isolate()" in c.read_text() for c in found), f"{a}: no conftest.py cuts it off"


def test_services_say_they_are_real_only_when_run():
    for f in ("app.py", "room_in_app.py", "room_service/__main__.py", "stream_service/__main__.py",
              "show_service/__main__.py", "dot_service/__main__.py", "aquarium/service/__main__.py"):
        t = (REPO / f).read_text()
        assert re.search(r'^if __name__ == [\'"]__main__[\'"]:.*\n    import smconfig\.devices\n    smconfig\.devices\.real\(', t, re.M), f
        assert t.count("devices.real(") == 1, f

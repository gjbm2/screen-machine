"""tools/virtual_node's broadcast helper (the Windows side of artnet_lan.Nodes.reconfigure): what it sends on, where,
and what it answers. Nothing here touches the network: the node's sockets are fakes."""

from __future__ import annotations

import importlib.util
import pathlib
import struct

import pytest

from show_service import artnet_lan as al

SRC = pathlib.Path(__file__).resolve().parents[2] / "tools" / "virtual_node" / "virtual_node.py"
spec = importlib.util.spec_from_file_location("virtual_node_under_test", SRC)
vn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vn)

WSL = ("172.28.250.9", 51000)


class Sock:
    def __init__(self, log, *a):
        self.log, self.bound = log, None

    def setsockopt(self, *a):
        pass

    def bind(self, addr):
        self.bound = addr

    def sendto(self, data, addr):
        self.log.append((self.bound, tuple(addr), bytes(data)))

    def close(self):
        pass


@pytest.fixture
def node(monkeypatch):
    sent: list = []
    monkeypatch.setattr(vn.socket, "socket", lambda *a: Sock(sent))
    monkeypatch.setattr(vn, "local_ip_towards", lambda addr: "192.168.1.205")
    a = vn.argparse.Namespace(universe=1, failsafe="hold", port=6455, relay_replies=6456, short_name="SM Virtual Node",
                              long_name="x", refresh=40, loss_s=4.0, reply_to_6454=False, bind="0.0.0.0")
    n = vn.Node(a)
    n.sock = Sock(sent)
    n.sock.bound = "main"
    n.relay["bound"] = True
    return n, sent


def test_the_same_wire_as_show_service():
    assert (vn.BCAST_MAGIC, vn.BCAST_VER, vn.BCAST_OPS) == (al.RELAY_MAGIC, al.RELAY_VER, al.RELAY_OPS)
    assert (vn.BCAST_SENT, vn.BCAST_NO_INTERFACE, vn.BCAST_NOT_ALLOWED, vn.BCAST_FAILED, vn.BCAST_HEARS) == (
        al.RELAY_SENT, al.RELAY_NO_INTERFACE, al.RELAY_NOT_ALLOWED, al.RELAY_FAILED, al.RELAY_HEARS)


def test_an_address_is_broadcast_from_the_boxs_network_and_acked(node):
    n, sent = node
    prog = al.build_artipprog("192.168.1.5", 24)
    n.on_broadcast(al.build_relay(prog, "192.168.1.5", 24), WSL)
    assert sent[0] == (("192.168.1.205", 0), ("255.255.255.255", 6454), prog)
    ack = al.parse_relay_ack(sent[1][2])
    assert sent[1][:2] == ("main", WSL) and ack == {"status": al.RELAY_SENT, "hears": True, "src": "192.168.1.205"}
    assert n.status()["broadcast"]["sent"] == 1


def test_never_onto_a_network_the_box_isnt_on_and_never_anything_else(node):
    n, sent = node
    # the box's address here is 192.168.50.10/24, and this machine's way there is its 192.168.1.205: not that network
    n.on_broadcast(al.build_relay(al.build_artipprog("192.168.50.10", 24), "192.168.50.10", 24), WSL)
    assert len(sent) == 1 and al.parse_relay_ack(sent[0][2])["status"] == al.RELAY_NO_INTERFACE
    dmx = b"Art-Net\x00" + struct.pack("<H", 0x5000) + bytes(8) + bytes(4)
    n.on_broadcast(al.build_relay(dmx, "192.168.1.5", 24), WSL)
    n.on_broadcast(b"SM-Bcast\x01", WSL)
    assert [al.parse_relay_ack(s[2])["status"] for s in sent[1:]] == [al.RELAY_NOT_ALLOWED] * 2
    assert all(s[1] == WSL for s in sent) and n.status()["broadcast"]["refused"] == 3


def test_replies_on_its_own_6454_go_to_the_controllers_socket(node):
    n, sent = node
    n.a.port, n.a.relay_replies = 6454, 0                               # the laptop
    assert n.hears_here()
    reply = bytearray(239)
    reply[:8] = b"Art-Net\x00"
    reply[8:10] = struct.pack("<H", 0x2100)
    n.pass_reply(bytes(reply), ("192.168.50.10", 6454))                 # no controller yet: dropped
    n.controller, n.controller_addr = WSL[0], WSL
    n.pass_reply(bytes(reply), ("192.168.50.10", 6454))
    reply[201:207] = n.mac
    n.pass_reply(bytes(reply), ("192.168.50.1", 6454))                  # our own: never
    assert len(sent) == 1 and sent[0][:2] == ("main", WSL)

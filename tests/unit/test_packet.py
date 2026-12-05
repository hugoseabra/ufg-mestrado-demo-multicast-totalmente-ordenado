from tom.core.packet import Packet


def test_packet_roundtrip():
    p = Packet(sender=2, seq=0, ts=8, kind="ACK", ref=(6, 1))
    assert Packet.from_json(p.to_json()) == p
    assert p.key == (8, 2)


def test_payload_roundtrip():
    p = Packet(sender=1, seq=3, ts=6, kind="MSG", payload={"op": "deposit", "amount": "100"})
    q = Packet.from_json(p.to_json())
    assert q == p
    assert q.ref is None

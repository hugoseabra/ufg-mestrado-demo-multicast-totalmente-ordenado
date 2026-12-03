import asyncio

from tom.core.packet import Packet
from tom.net.shaper import LinkShaper
from tom.net.tcp import TcpTransport
from tom.node.config import NodeConfig


def test_clear_drops_pending_and_delayed_lines():
    async def scenario():
        cfg = NodeConfig(node_id=1, listen_host="127.0.0.1", protocol_port=17990,
                         peers={2: "127.0.0.1:17991"})  # peer 2 is down: lines stay queued
        t = TcpTransport(cfg, lambda p: None, shaper=LinkShaper(0, {}, overrides={(1, 2): 50}))
        await t.start()
        t.send_all(Packet(sender=1, seq=0, ts=1, kind="MSG"))   # delayed by the shaper
        t.set_shaper(None)
        t.send_all(Packet(sender=1, seq=1, ts=2, kind="MSG"))   # queued
        t.clear()
        await asyncio.sleep(0.1)  # the delayed line must not land after clear()
        size = t._queues[2].qsize()
        await t.stop()
        return size

    assert asyncio.run(scenario()) == 0

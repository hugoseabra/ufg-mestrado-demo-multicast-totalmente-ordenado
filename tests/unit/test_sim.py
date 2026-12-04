from decimal import Decimal

from tom.core.packet import Packet
from tom.net.shaper import INTER_MS, INTRA_MS, LinkShaper
from tom.sim.cluster import SimCluster
from tom.sim.network import SimNetwork

DEP = {"op": "deposit", "amount": "100"}
INT = {"op": "interest", "percent": "1"}


def test_matrices():
    assert INTRA_MS[(1, 2)] == 1
    assert (1, 5) not in INTRA_MS
    assert INTER_MS[(1, 2)] == 1
    assert INTER_MS[(5, 8)] == 1
    assert INTER_MS[(1, 5)] == 35
    assert INTER_MS[(8, 4)] == 35


def test_inter_latency():
    net = SimNetwork(LinkShaper(seed=0, base_ms=INTER_MS))
    seen = []
    net.register(5, lambda p: seen.append(net.now_ms))
    net.send(1, 5, Packet(sender=1, seq=0, ts=1, kind="MSG"))
    net.run_until_idle()
    assert seen == [35]


def test_overrides_win():
    s = LinkShaper(seed=0, base_ms=INTER_MS, overrides={(1, 5): 800})
    assert s.delay(1, 5) == 800
    assert s.delay(5, 1) == 35


def arrival_order(seed):
    net = SimNetwork(LinkShaper(seed=seed, base_ms=INTER_MS, reorder=True))
    seen = []
    net.register(5, lambda p: seen.append(p.seq))
    for seq in (0, 1):
        net.send(1, 5, Packet(sender=1, seq=seq, ts=seq + 1, kind="MSG"))
    net.run_until_idle()
    return seen


def test_reorder_breaks_link_order():
    assert any(arrival_order(seed) == [1, 0] for seed in range(20))


def test_same_seed_same_result():
    assert [arrival_order(s) for s in range(10)] == [arrival_order(s) for s in range(10)]
    c1 = cluster(seed=7, jitter=5.0).run()
    c2 = cluster(seed=7, jitter=5.0).run()
    assert {n: r.log for n, r in c1.nodes.items()} == {n: r.log for n, r in c2.nodes.items()}


def cluster(mode="tom", seed=0, jitter=0.0):
    c = SimCluster(
        [1, 2, 5, 6], mode, True, {}, False, "account", LinkShaper(seed=seed, base_ms=INTER_MS, jitter_ms=jitter)
    )
    c.op(0, 1, DEP)
    c.op(0, 5, INT)
    return c


def test_naive_inter_diverges_tom_converges():
    naive = cluster("naive").run()
    assert naive.nodes[1].balance == Decimal("1111.00")
    assert naive.nodes[5].balance == Decimal("1110.00")
    tom = cluster("tom").run()
    assert len({r.balance for r in tom.nodes.values()}) == 1
    assert len({r.log_hash for r in tom.nodes.values()}) == 1
    assert tom.mode == "tom"
    assert tom.packets == 2 * 3 + 2 * 3 * 3


def test_stopped_node_neither_sends_nor_receives():
    c = SimCluster([1, 2, 3], "naive", True, {}, False, "account", LinkShaper(seed=0, base_ms=INTRA_MS))
    c.stop(0, 3)
    c.op(1, 1, DEP)
    c.op(2, 3, INT)
    r = c.run()
    assert r.nodes[3].log == []
    assert r.nodes[2].log == r.nodes[1].log == [(1, 1)]


def test_first_packet_delay_only_hits_the_first_packet_of_a_link():
    s = LinkShaper(seed=0, base_ms=INTER_MS, first_packet_delay={(5, 1): 300})
    assert s.delay(5, 1) == 335  # first packet on 5->1: base + 300
    assert s.delay(5, 1) == 35  # the next one is not delayed
    assert s.delay(5, 6) == 1  # other links untouched


def test_first_packet_delay_lets_the_ack_overtake_the_message():
    net = SimNetwork(LinkShaper(seed=0, base_ms=INTER_MS, first_packet_delay={(5, 1): 300}))
    seen = []
    net.register(1, lambda p: seen.append(p.seq))
    for seq in (0, 1):
        net.send(5, 1, Packet(sender=5, seq=seq, ts=seq + 1, kind="MSG"))
    net.run_until_idle()
    assert seen == [1, 0]

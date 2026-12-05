"""Slide 15/16 (§5.2, p. 263-264): m1 and m2 concurrent; P3 and P4 receive m2 before m1,
yet every process delivers m1 then m2. One clock rule (slide 14's): sending an ACK ticks
the clock, so P1/P2 values are one above slide 16 (PRD §15, design §7)."""

from tom.core.middleware import Middleware


def test_slide15_concurrent_m2():
    initial = {1: 5, 2: 4, 3: 8, 4: 7}
    n = {i: Middleware(i, [1, 2, 3, 4], "tom", initial_clock=c, wall=lambda: 0.0) for i, c in initial.items()}
    pk = {}

    pk["m1"] = n[1].multicast({"op": "deposit", "amount": "100"}).send[0]
    pk["ack1_2"] = n[2].receive(pk["m1"]).send[0]
    pk["m2"] = n[2].multicast({"op": "interest", "percent": "1"}).send[0]

    n[1].receive(pk["ack1_2"])
    pk["ack2_1"] = n[1].receive(pk["m2"]).send[0]

    n[3].receive(pk["ack1_2"])
    pk["ack2_3"] = n[3].receive(pk["m2"]).send[0]
    pk["ack1_3"] = n[3].receive(pk["m1"]).send[0]

    n[4].receive(pk["ack2_3"])
    n[4].receive(pk["ack1_2"])
    pk["ack2_4"] = n[4].receive(pk["m2"]).send[0]
    n[4].receive(pk["ack1_3"])
    pk["ack1_4"] = n[4].receive(pk["m1"]).send[0]

    ts = {k: p.ts for k, p in pk.items()}
    assert ts == {"m1": 6, "ack1_2": 8, "m2": 9, "ack2_1": 11, "ack2_3": 11, "ack1_3": 13, "ack2_4": 15, "ack1_4": 18}
    assert n[3].clock == 13
    assert n[4].clock == 18

    rest = {
        1: ["ack2_3", "ack1_3", "ack2_4", "ack1_4"],
        2: ["m1_dup_skip", "ack2_3", "ack2_1", "ack1_3", "ack2_4", "ack1_4"],
        3: ["ack2_4", "ack2_1", "ack1_4"],
        4: ["ack2_1"],
    }
    for i, names in rest.items():
        for name in names:
            if name in pk:
                n[i].receive(pk[name])

    assert n[3].arrivals[:2] == [(9, 2), (6, 1)]
    assert n[4].arrivals == [(9, 2), (6, 1)]
    assert all(x.log == [(6, 1), (9, 2)] for x in n.values())

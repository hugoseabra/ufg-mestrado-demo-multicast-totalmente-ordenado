"""Space-time diagram in the style of slide 14 (PRD §9).

One line per replica, an arrow from each send to each receive, Lamport clock
annotated on each event. Events are placed by each node's wall clock. Between
machines the sync error can be as large as the 1 ms intra-region latency, so a
receive could look earlier than its send; drawing rule: a receive is never
drawn before its send (moved to send + EPS).
"""

from __future__ import annotations

from pathlib import Path

from tom.runner.metrics import RunResult

EPS_S = 0.0002
NAMES = {1: "va-a", 2: "va-b", 3: "va-c", 4: "va-d", 5: "or-a", 6: "or-b", 7: "or-c", 8: "or-d"}
SHOWN = {"SEND", "RECV", "DELIVERED", "CS_ENTER", "CS_EXIT"}


def layout(result: RunResult):
    """Returns (points, arrows). points: (x_seconds, node, event); arrows: ((x, node), (x, node), kind)."""
    sends = {}
    for n in result.nodes.values():
        for e in n.events:
            if e.kind == "SEND":
                sends[(n.node, e.key, e.packet_kind)] = e.wall
    points, arrows = [], []
    for n in result.nodes.values():
        for e in n.events:
            if e.kind not in SHOWN:
                continue
            x = e.wall
            if e.kind == "RECV" and e.peer is not None:
                sx = sends.get((e.peer, e.key, e.packet_kind))
                if sx is not None:
                    x = max(x, sx + EPS_S)
                    arrows.append(((sx, e.peer), (x, n.node), e.packet_kind))
            points.append((x, n.node, e))
    return points, arrows


def draw_spacetime(result: RunResult, path: Path, title: str) -> None:
    """Draws the diagram of a run to a PNG file."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    points, arrows = layout(result)
    nodes = sorted(result.nodes)
    row = {n: i for i, n in enumerate(reversed(nodes))}
    t0 = min(p[0] for p in points) if points else 0.0
    ms = lambda x: (x - t0) * 1000.0  # noqa: E731
    small = len(points) <= 150
    fig, ax = plt.subplots(figsize=(14, 1.0 + 0.8 * len(nodes)))
    span = max((ms(p[0]) for p in points), default=1.0) or 1.0
    for n in nodes:
        ax.hlines(row[n], 0, span * 1.02, color="#444", lw=1)
        ax.text(-span * 0.01, row[n], f"P{n} {NAMES.get(n, '')}", ha="right", va="center", fontsize=9)
    colors = {"MSG": "#1f6feb", "ACK": "#9aa4b2", "ENTER": "#8250df", "RELEASE": "#bf8700"}
    for (sx, sn), (dx, dn), kind in arrows:
        ax.annotate(
            "",
            xy=(ms(dx), row[dn]),
            xytext=(ms(sx), row[sn]),
            arrowprops={
                "arrowstyle": "->",
                "color": colors.get(kind, "#666"),
                "lw": 1.2 if kind in ("MSG", "ENTER") else 0.6,
                "alpha": 0.9 if small else 0.35,
            },
        )
    labels: dict[tuple[float, int], list[str]] = {}
    for x, n, e in points:
        marker = {"DELIVERED": "s", "CS_ENTER": "^", "CS_EXIT": "v"}.get(e.kind, "o")
        ax.plot(ms(x), row[n], marker, color="#d1242f" if e.kind == "DELIVERED" else "#222", ms=4 if small else 2)
        if small and e.kind in ("SEND", "RECV"):
            # events at the same instant on one node share a label: "7→8"
            slot = labels.setdefault((round(ms(x), 1), n), [])
            if str(e.clock) not in slot:
                slot.append(str(e.clock))
    for (x, n), clocks in labels.items():
        ax.text(x, row[n] + 0.12, "→".join(clocks), fontsize=7, ha="center")
    ax.set_yticks([])
    ax.set_xlabel("tempo (ms, relógio de parede de cada nó)")
    ax.set_title(title + "  —  azul: mensagem, cinza: ACK, quadrado vermelho: entrega")
    ax.set_xlim(-span * 0.12, span * 1.04)
    ax.set_ylim(-0.6, len(nodes) - 0.4)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)

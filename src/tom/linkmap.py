"""Per-link values (delays in ms) keyed by ``(src, dst)``, for pydantic boundary models.

Accepted on input as a list of ``{src, dst, ms}`` (scenario YAML), a ``{"src->dst": ms}`` map
(node config, control API) or a ``{(src, dst): ms}`` dict (Python callers). Serialized as the
``"src->dst"`` map, which JSON and YAML can hold.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer


def parse_links(value: Any) -> dict[tuple[int, int], float]:
    """Normalizes the three accepted shapes into ``{(src, dst): ms}``."""
    if not value:
        return {}
    if isinstance(value, list):
        return {(int(o["src"]), int(o["dst"])): float(o["ms"]) for o in value}
    out: dict[tuple[int, int], float] = {}
    for k, v in dict(value).items():
        if isinstance(k, str):
            a, b = k.split("->")
            out[(int(a), int(b))] = float(v)
        else:
            out[(int(k[0]), int(k[1]))] = float(v)
    return out


def dump_links(value: dict[tuple[int, int], float]) -> dict[str, float]:
    """Serializes ``{(src, dst): ms}`` as ``{"src->dst": ms}``."""
    return {f"{a}->{b}": ms for (a, b), ms in value.items()}


LinkMap = Annotated[
    dict[tuple[int, int], float],
    BeforeValidator(parse_links),
    PlainSerializer(dump_links, return_type=dict),
]

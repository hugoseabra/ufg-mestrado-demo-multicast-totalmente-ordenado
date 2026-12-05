"""Boundary models (pydantic): node config and scenario files are validated on load."""

import pytest
from pydantic import ValidationError

from tom.node.config import NodeConfig, ShaperConfig
from tom.runner.scenario import NetSpec, load_scenario


def test_shaper_links_accept_list_and_map_and_serialize_as_map():
    a = ShaperConfig.model_validate({"enabled": True, "overrides": [{"src": 1, "dst": 5, "ms": 800}]})
    b = ShaperConfig.model_validate({"enabled": True, "overrides": {"1->5": 800}})
    assert a.overrides == b.overrides == {(1, 5): 800.0}
    assert a.model_dump()["overrides"] == {"1->5": 800.0}


def test_node_config_rejects_unknown_mode():
    with pytest.raises(ValidationError):
        NodeConfig.model_validate({"node_id": 1, "mode": "tom2"})


def test_node_config_peers_keys_are_ints():
    cfg = NodeConfig.model_validate({"node_id": 1, "peers": {"2": "10.0.0.2", "3": "h:7001"}})
    assert cfg.members == [1, 2, 3]
    assert cfg.peer_address(3) == ("h", 7001)


def test_netspec_links_from_list():
    n = NetSpec.model_validate({"first_packet_delay": [{"src": 5, "dst": 1, "ms": 300}]})
    assert n.first_packet_delay == {(5, 1): 300.0}


def test_scenario_typo_is_rejected(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("id: z\ntitle: t\ntopology: inter\nmodes: [tom]\nexpcet: {}\n")
    with pytest.raises(ValidationError, match="expcet"):
        load_scenario(p)


def test_scenario_bad_topology_is_rejected(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("id: z\ntitle: t\ntopology: mars\nmodes: [tom]\n")
    with pytest.raises(ValidationError):
        load_scenario(p)

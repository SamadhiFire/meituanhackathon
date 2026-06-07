from __future__ import annotations

from app.mock_catalog import extreme_mock_catalog


def test_extreme_dataset_is_large_enough():
    manifest = extreme_mock_catalog.manifest
    assert manifest["total_records"] >= 10000
    assert manifest["domain_counts"]["tour"] >= 2000
    assert manifest["domain_counts"]["food"] >= 1800
    assert manifest["domain_counts"]["travel"] >= 2500
    assert manifest["exception_rule_count"] >= 100
    assert manifest["scenario_bundle_count"] >= 100


def test_every_searchable_entity_has_eval_intents_and_traps():
    for domain in ("tour", "food", "stay", "travel", "shopping", "entertainment"):
        records = extreme_mock_catalog.domain_records(domain)
        for item in records[:250]:
            assert item["evaluation_intents"]
            assert item["trap_tags"]
            assert item["trap_details"]


def test_entity_relations_and_bundle_links_are_self_consistent():
    area_ids = {area["area_id"] for area in extreme_mock_catalog.areas}
    entity_index = extreme_mock_catalog.entity_index

    for domain in ("tour", "food", "stay", "shopping", "entertainment"):
        for item in extreme_mock_catalog.domain_records(domain)[:400]:
            assert item["area_id"] in area_ids

    for route in extreme_mock_catalog.travel[:500]:
        assert route["from_area_id"] in area_ids
        assert route["to_area_id"] in area_ids

    for rule in extreme_mock_catalog.exception_rules:
        assert rule["entity_id"] in entity_index
        assert rule["domain"] in {"tour", "food", "stay", "travel", "shopping", "entertainment"}

    for bundle in extreme_mock_catalog.scenario_bundles:
        assert bundle["profile_id"] in entity_index
        assert bundle["weather_id"] in entity_index
        assert bundle["chain"]
        assert bundle["route_chain"]
        for node in bundle["chain"]:
            assert node["entity_id"] in entity_index
        for route in bundle["route_chain"]:
            assert route["entity_id"] in entity_index
        for rule_id in bundle["active_exception_rule_ids"]:
            assert any(rule["rule_id"] == rule_id for rule in extreme_mock_catalog.exception_rules)


def test_combo_coverage_and_domain_rule_coverage():
    combo_types = {bundle["combo_type"] for bundle in extreme_mock_catalog.scenario_bundles}
    assert combo_types == {
        "all_green",
        "single_tight",
        "single_sold_out",
        "double_full",
        "full_chain_failure",
    }

    rule_domains = {rule["domain"] for rule in extreme_mock_catalog.exception_rules}
    assert rule_domains == {
        "tour",
        "food",
        "stay",
        "travel",
        "shopping",
        "entertainment",
    }

    affected_domains = set()
    for bundle in extreme_mock_catalog.scenario_bundles:
        affected_domains.update(bundle["affected_domains"])
    assert affected_domains == {
        "tour",
        "food",
        "stay",
        "travel",
        "shopping",
        "entertainment",
    }

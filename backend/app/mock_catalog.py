from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path
from typing import Any

from app.config import EXTREME_MOCK_DATA_DIR


DOMAIN_FILE_MAP = {
    "tour": "tour_items.json",
    "food": "food_items.json",
    "stay": "stay_items.json",
    "travel": "travel_routes.json",
    "shopping": "shopping_items.json",
    "entertainment": "entertainment_items.json",
    "user_profile": "user_profiles.json",
    "weather": "weather_profiles.json",
}


class ExtremeMockCatalog:
    def __init__(self, data_dir: Path = EXTREME_MOCK_DATA_DIR) -> None:
        self.data_dir = data_dir

    def _read_json(self, filename: str) -> list[dict[str, Any]] | dict[str, Any]:
        with (self.data_dir / filename).open("r", encoding="utf-8") as file:
            return json.load(file)

    @cached_property
    def manifest(self) -> dict[str, Any]:
        return self._read_json("manifest.json")  # type: ignore[return-value]

    @cached_property
    def areas(self) -> list[dict[str, Any]]:
        return self._read_json("areas.json")  # type: ignore[return-value]

    @cached_property
    def tour(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["tour"])  # type: ignore[return-value]

    @cached_property
    def food(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["food"])  # type: ignore[return-value]

    @cached_property
    def stay(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["stay"])  # type: ignore[return-value]

    @cached_property
    def travel(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["travel"])  # type: ignore[return-value]

    @cached_property
    def shopping(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["shopping"])  # type: ignore[return-value]

    @cached_property
    def entertainment(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["entertainment"])  # type: ignore[return-value]

    @cached_property
    def user_profiles(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["user_profile"])  # type: ignore[return-value]

    @cached_property
    def weather_profiles(self) -> list[dict[str, Any]]:
        return self._read_json(DOMAIN_FILE_MAP["weather"])  # type: ignore[return-value]

    @cached_property
    def exception_rules(self) -> list[dict[str, Any]]:
        return self._read_json("inventory_exception_rules.json")  # type: ignore[return-value]

    @cached_property
    def scenario_bundles(self) -> list[dict[str, Any]]:
        return self._read_json("scenario_bundles.json")  # type: ignore[return-value]

    @cached_property
    def entity_index(self) -> dict[str, dict[str, Any]]:
        index: dict[str, dict[str, Any]] = {}
        for domain in ("tour", "food", "stay", "travel", "shopping", "entertainment"):
            for item in self.domain_records(domain):
                index[item["entity_id"]] = item
        for item in self.user_profiles:
            index[item["profile_id"]] = item
        for item in self.weather_profiles:
            index[item["weather_id"]] = item
        return index

    def domain_records(self, domain: str) -> list[dict[str, Any]]:
        if domain not in DOMAIN_FILE_MAP:
            raise KeyError(f"Unknown domain: {domain}")
        attribute_name = {
            "user_profile": "user_profiles",
            "weather": "weather_profiles",
        }.get(domain, domain)
        return getattr(self, attribute_name)

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        return self.entity_index.get(entity_id)

    def get_scenario_bundle(self, bundle_id: str) -> dict[str, Any] | None:
        for bundle in self.scenario_bundles:
            if bundle["bundle_id"] == bundle_id:
                return bundle
        return None

    def get_rules_for_entity(self, entity_id: str) -> list[dict[str, Any]]:
        return [rule for rule in self.exception_rules if rule["entity_id"] == entity_id]

    def search_entities(
        self,
        domain: str,
        *,
        subtype: str | None = None,
        area_id: str | None = None,
        intent: str | None = None,
        trap_tag: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        records = self.domain_records(domain)
        filtered: list[dict[str, Any]] = []
        for item in records:
            if subtype and item.get("subtype") != subtype:
                continue
            if area_id and item.get("area_id") != area_id:
                continue
            if intent and intent not in item.get("evaluation_intents", []):
                continue
            if trap_tag and trap_tag not in item.get("trap_tags", []):
                continue
            filtered.append(item)
            if len(filtered) >= limit:
                break
        return filtered


extreme_mock_catalog = ExtremeMockCatalog()

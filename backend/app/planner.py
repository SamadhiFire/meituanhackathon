from __future__ import annotations

import re
from dataclasses import dataclass

from app.mock_catalog import extreme_mock_catalog
from app.scheduler import apply_default_constraints
from app.schemas import (
    Audience,
    BudgetBand,
    DurationPreference,
    IndoorPreference,
    MockToolResult,
    PlanCard,
    PlanStop,
    PlanFocus,
    StartTimePreference,
    TaskConstraints,
)


SCENARIO_TO_COMBO_TYPE = {
    "normal": "all_green",
    "sold_out": "single_sold_out",
    "timeout": "single_tight",
    "hold_fail": "double_full",
    "double_full": "double_full",
    "full_chain_failure": "full_chain_failure",
}

SCENARIO_TO_WEATHER = {
    "normal": "cloudy",
    "sold_out": "light_rain",
    "timeout": "weekend_peak",
    "hold_fail": "heavy_rain",
    "double_full": "heavy_rain",
    "full_chain_failure": "thunderstorm",
}

AUDIENCE_PRIMARY_INTENT = {
    Audience.FAMILY: "family_release",
    Audience.FRIENDS: "friends_fun",
    Audience.COUPLE: "art_date",
}

AUDIENCE_FOOD_INTENT = {
    Audience.FAMILY: "family_dinner",
    Audience.FRIENDS: "group_meal",
    Audience.COUPLE: "date_chat",
}

AUDIENCE_TAIL_INTENT = {
    Audience.FAMILY: "city_gift_buy",
    Audience.FRIENDS: "night_group",
    Audience.COUPLE: "date_gift",
}

FOCUS_TOUR_SUBTYPES = {
    PlanFocus.EAT_CHAT: ("venue", "activity"),
    PlanFocus.ART_CULTURE: ("exhibition", "venue"),
    PlanFocus.INDOOR_PLAY: ("venue", "activity"),
    PlanFocus.WALK_AND_SHOP: ("scenic", "activity"),
}

FOCUS_FOOD_SUBTYPES = {
    PlanFocus.EAT_CHAT: ("restaurant", "cafe_dessert", "snack"),
    PlanFocus.ART_CULTURE: ("cafe_dessert", "restaurant"),
    PlanFocus.INDOOR_PLAY: ("restaurant", "late_night"),
    PlanFocus.WALK_AND_SHOP: ("snack", "cafe_dessert", "restaurant"),
}

FOCUS_ENTERTAINMENT_SUBTYPES = {
    PlanFocus.EAT_CHAT: ("board_game", "diy"),
    PlanFocus.ART_CULTURE: ("diy", "board_game"),
    PlanFocus.INDOOR_PLAY: ("board_game", "ktv", "escape_room", "script_kill", "arcade", "diy"),
    PlanFocus.WALK_AND_SHOP: ("arcade", "board_game", "diy"),
}

FOCUS_SHOPPING_SUBTYPES = {
    PlanFocus.EAT_CHAT: ("mall", "gift"),
    PlanFocus.ART_CULTURE: ("gift", "specialty"),
    PlanFocus.INDOOR_PLAY: ("mall", "gift"),
    PlanFocus.WALK_AND_SHOP: ("mall", "gift", "specialty"),
}


@dataclass
class PlanningArtifact:
    candidates: list[PlanCard]
    applied_constraints: TaskConstraints
    assumptions: list[str]
    mock_results: dict[str, MockToolResult]


@dataclass
class PartialPlanLocks:
    locked_activity_name: str | None = None
    locked_restaurant_name: str | None = None
    avoid_activity_names: set[str] | None = None
    avoid_restaurant_names: set[str] | None = None


def build_candidate_plans(
    scenario_id: str,
    constraints: TaskConstraints,
    partial_plan_locks: PartialPlanLocks | None = None,
) -> PlanningArtifact:
    applied_constraints, assumptions = apply_default_constraints(constraints)
    partial_plan_locks = partial_plan_locks or PartialPlanLocks()

    profile = _pick_profile(applied_constraints)
    weather = _pick_weather(scenario_id, profile["home_area_id"])
    combo_type = SCENARIO_TO_COMBO_TYPE.get(scenario_id, "all_green")

    mock_results = _build_mock_results(
        scenario_id=scenario_id,
        constraints=applied_constraints,
        profile=profile,
    )

    primary_bundles = _select_bundles(
        combo_type=combo_type,
        constraints=applied_constraints,
        profile=profile,
        partial_plan_locks=partial_plan_locks,
        limit=4,
        prefer_same_area=True,
    )
    fallback_bundles = _select_bundles(
        combo_type="all_green",
        constraints=applied_constraints,
        profile=profile,
        partial_plan_locks=partial_plan_locks,
        limit=3,
        prefer_same_area=False,
    )

    candidates: list[PlanCard] = []
    if combo_type == "all_green":
        candidates.extend(
            _build_catalog_mix_variants(
                constraints=applied_constraints,
                profile=profile,
                weather=weather,
                mock_results=mock_results,
                partial_plan_locks=partial_plan_locks,
            )
        )

    for index, bundle in enumerate(primary_bundles, start=1):
        candidate = _build_plan_from_bundle(
            bundle=bundle,
            profile=profile,
            weather=weather,
            constraints=applied_constraints,
            variant_rank=index,
            is_fallback_variant=False,
        )
        if candidate is not None:
            candidates.append(candidate)

    for index, bundle in enumerate(fallback_bundles, start=1):
        candidate = _build_plan_from_bundle(
            bundle=bundle,
            profile=profile,
            weather=weather,
            constraints=applied_constraints,
            variant_rank=index,
            is_fallback_variant=True,
        )
        if candidate is not None:
            candidates.append(candidate)

    candidates.extend(
        _build_partial_lock_variants(
            constraints=applied_constraints,
            partial_plan_locks=partial_plan_locks,
            profile=profile,
            weather=weather,
        )
    )

    mock_results["scenario_bundles"] = MockToolResult(
        items=[
            {
                "bundle_id": bundle["bundle_id"],
                "combo_type": bundle["combo_type"],
                "profile_id": bundle["profile_id"],
                "weather_id": bundle["weather_id"],
                "active_exception_rule_ids": bundle["active_exception_rule_ids"],
            }
            for bundle in [*primary_bundles, *fallback_bundles]
        ],
        status="ok",
        error_code=None,
        scenario_id=scenario_id,
        latency_ms=180,
    )

    candidates = _dedupe_candidates(candidates)

    return PlanningArtifact(
        candidates=candidates,
        applied_constraints=applied_constraints,
        assumptions=assumptions,
        mock_results=mock_results,
    )


def _pick_profile(constraints: TaskConstraints) -> dict:
    audience_value = constraints.audience.value
    budget_value = constraints.budget_band.value
    indoor_value = constraints.indoor_preference.value

    candidates = [
        profile
        for profile in extreme_mock_catalog.user_profiles
        if profile["audience"] == audience_value
    ]
    if not candidates:
        return extreme_mock_catalog.user_profiles[0]

    candidates.sort(
        key=lambda profile: (
            -_score_profile(profile, constraints),
            profile["profile_id"],
        )
    )
    return candidates[0]


def _score_profile(profile: dict, constraints: TaskConstraints) -> int:
    score = 0

    if profile["budget_band"] == constraints.budget_band.value:
        score += 24
    if profile["indoor_preference"] == constraints.indoor_preference.value:
        score += 16

    if constraints.party_size is not None:
        score += max(0, 18 - abs(int(profile["party_size"]) - constraints.party_size) * 4)

    if constraints.duration_preference is not None and _profile_matches_duration(profile, constraints.duration_preference):
        score += 10

    if constraints.plan_focus is not None:
        score += _profile_focus_score(profile, constraints.plan_focus)

    return score


def _pick_weather(scenario_id: str, area_id: str) -> dict:
    expected_condition = SCENARIO_TO_WEATHER.get(scenario_id, "cloudy")
    candidates = [
        profile
        for profile in extreme_mock_catalog.weather_profiles
        if profile["condition"] == expected_condition and profile["area_bias_id"] == area_id
    ]
    if candidates:
        return candidates[0]

    fallback_candidates = [
        profile
        for profile in extreme_mock_catalog.weather_profiles
        if profile["condition"] == expected_condition
    ]
    return fallback_candidates[0]


def _build_mock_results(
    scenario_id: str,
    constraints: TaskConstraints,
    profile: dict,
) -> dict[str, MockToolResult]:
    audience = constraints.audience
    area_id = profile["home_area_id"]
    primary_intent = _resolve_primary_intent(constraints, audience)
    food_intent = _resolve_food_intent(constraints, audience)
    tail_intent = _resolve_tail_intent(constraints, audience)

    tour_items = _search_domain_items(
        "tour",
        area_id=area_id,
        intent=primary_intent,
        preferred_subtypes=_preferred_tour_subtypes(constraints),
        indoor_preference=constraints.indoor_preference,
        start_time_preference=constraints.start_time_preference,
        limit=18,
    )
    food_items = _search_domain_items(
        "food",
        area_id=area_id,
        intent=food_intent,
        preferred_subtypes=_preferred_food_subtypes(constraints),
        indoor_preference=constraints.indoor_preference,
        start_time_preference=constraints.start_time_preference,
        limit=18,
    )
    entertainment_items = _search_domain_items(
        "entertainment",
        area_id=area_id,
        intent=tail_intent,
        preferred_subtypes=_preferred_entertainment_subtypes(constraints),
        indoor_preference=constraints.indoor_preference,
        start_time_preference=constraints.start_time_preference,
        limit=18,
    )
    shopping_items = _search_domain_items(
        "shopping",
        area_id=area_id,
        intent=tail_intent,
        preferred_subtypes=_preferred_shopping_subtypes(constraints),
        indoor_preference=IndoorPreference.NO_PREFERENCE,
        start_time_preference=constraints.start_time_preference,
        limit=18,
    )
    stay_items = extreme_mock_catalog.search_entities(
        "stay",
        area_id=area_id,
        limit=18,
    )
    travel_items = [
        route
        for route in extreme_mock_catalog.travel
        if route["from_area_id"] == area_id and route["is_feasible"]
    ][:24]

    results = {
        "tour": _build_result("tour", tour_items, scenario_id),
        "food": _build_result("food", food_items, scenario_id),
        "entertainment": _build_result("entertainment", entertainment_items, scenario_id),
        "shopping": _build_result("shopping", shopping_items, scenario_id),
        "stay": _build_result("stay", stay_items, scenario_id),
        "travel": _build_result("travel", travel_items, scenario_id),
    }
    return results


def _filter_indoor(items: list[dict], indoor_preference: IndoorPreference) -> list[dict]:
    if indoor_preference == IndoorPreference.NO_PREFERENCE:
        return items

    desired_flag = indoor_preference == IndoorPreference.INDOOR
    matched = [item for item in items if bool(item.get("is_indoor")) == desired_flag]
    return matched or items


def _filter_by_start_time(
    items: list[dict],
    start_time_preference: StartTimePreference | None,
) -> list[dict]:
    if start_time_preference is None:
        return items

    matched = [
        item for item in items if _entity_matches_start_time(item, start_time_preference)
    ]
    return matched or items


def _build_result(domain: str, items: list[dict], scenario_id: str) -> MockToolResult:
    latency_map = {
        "tour": 170,
        "food": 140,
        "travel": 120,
        "shopping": 130,
        "entertainment": 150,
        "stay": 160,
    }
    return MockToolResult(
        items=items,
        status="ok",
        error_code=None,
        scenario_id=scenario_id,
        latency_ms=latency_map.get(domain, 150),
    )


def _resolve_primary_intent(constraints: TaskConstraints, audience: Audience) -> str:
    if constraints.plan_focus == PlanFocus.ART_CULTURE:
        return "art_date" if audience == Audience.COUPLE else "half_day_plan"
    if constraints.duration_preference == DurationPreference.NIGHT:
        return "quiet_half_day" if audience == Audience.COUPLE else AUDIENCE_PRIMARY_INTENT[audience]
    if constraints.plan_focus == PlanFocus.WALK_AND_SHOP:
        return "city_relax"
    return AUDIENCE_PRIMARY_INTENT[audience]


def _resolve_food_intent(constraints: TaskConstraints, audience: Audience) -> str:
    if constraints.plan_focus == PlanFocus.EAT_CHAT and audience == Audience.COUPLE:
        return "date_chat"
    return AUDIENCE_FOOD_INTENT[audience]


def _resolve_tail_intent(constraints: TaskConstraints, audience: Audience) -> str:
    if constraints.duration_preference == DurationPreference.NIGHT:
        return "night_group" if audience == Audience.FRIENDS else AUDIENCE_TAIL_INTENT[audience]
    return AUDIENCE_TAIL_INTENT[audience]


def _preferred_tour_subtypes(constraints: TaskConstraints) -> tuple[str, ...]:
    if constraints.plan_focus is None:
        return ()
    return FOCUS_TOUR_SUBTYPES[constraints.plan_focus]


def _preferred_food_subtypes(constraints: TaskConstraints) -> tuple[str, ...]:
    if constraints.plan_focus is None:
        return ()
    return FOCUS_FOOD_SUBTYPES[constraints.plan_focus]


def _preferred_entertainment_subtypes(constraints: TaskConstraints) -> tuple[str, ...]:
    if constraints.plan_focus is None:
        return ()
    return FOCUS_ENTERTAINMENT_SUBTYPES[constraints.plan_focus]


def _preferred_shopping_subtypes(constraints: TaskConstraints) -> tuple[str, ...]:
    if constraints.plan_focus is None:
        return ()
    return FOCUS_SHOPPING_SUBTYPES[constraints.plan_focus]


def _search_domain_items(
    domain: str,
    *,
    area_id: str,
    intent: str | None,
    preferred_subtypes: tuple[str, ...],
    indoor_preference: IndoorPreference,
    start_time_preference: StartTimePreference | None,
    limit: int,
) -> list[dict]:
    items = extreme_mock_catalog.search_entities(
        domain,
        area_id=area_id,
        intent=intent,
        limit=max(limit * 2, 24),
    )
    if not items and intent is not None:
        items = extreme_mock_catalog.search_entities(
            domain,
            area_id=area_id,
            limit=max(limit * 2, 24),
        )
    items = _filter_indoor(items, indoor_preference)
    items = _filter_by_start_time(items, start_time_preference)
    if preferred_subtypes:
        items = sorted(
            items,
            key=lambda item: (
                0 if item.get("subtype") in preferred_subtypes else 1,
                preferred_subtypes.index(item.get("subtype")) if item.get("subtype") in preferred_subtypes else 99,
                item.get("entity_id", ""),
            ),
        )
    return items[:limit]


def _build_catalog_mix_variants(
    *,
    constraints: TaskConstraints,
    profile: dict,
    weather: dict,
    mock_results: dict[str, MockToolResult],
    partial_plan_locks: PartialPlanLocks,
) -> list[PlanCard]:
    if partial_plan_locks.locked_activity_name or partial_plan_locks.locked_restaurant_name:
        return []

    home_area_id = profile["home_area_id"]
    primary_intent = _resolve_primary_intent(constraints, constraints.audience)
    food_intent = _resolve_food_intent(constraints, constraints.audience)
    tail_intent = _resolve_tail_intent(constraints, constraints.audience)

    same_area_tour = _rank_entities(
        mock_results["tour"].items,
        constraints=constraints,
        preferred_subtypes=_preferred_tour_subtypes(constraints),
        intent=primary_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
    )
    same_area_food = _rank_entities(
        mock_results["food"].items,
        constraints=constraints,
        preferred_subtypes=_preferred_food_subtypes(constraints),
        intent=food_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
    )
    same_area_tail = _rank_entities(
        [*mock_results["entertainment"].items, *mock_results["shopping"].items],
        constraints=constraints,
        preferred_subtypes=(
            *_preferred_entertainment_subtypes(constraints),
            *_preferred_shopping_subtypes(constraints),
        ),
        intent=tail_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
    )

    cross_area_tour = _rank_entities(
        _domain_candidates("tour", constraints=constraints, intent=primary_intent, weather=weather),
        constraints=constraints,
        preferred_subtypes=_preferred_tour_subtypes(constraints),
        intent=primary_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
        prefer_other_area=True,
    )
    cross_area_food = _rank_entities(
        _domain_candidates("food", constraints=constraints, intent=food_intent, weather=weather),
        constraints=constraints,
        preferred_subtypes=_preferred_food_subtypes(constraints),
        intent=food_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
        prefer_other_area=True,
    )
    cross_area_tail = _rank_entities(
        [
            *_domain_candidates("entertainment", constraints=constraints, intent=tail_intent, weather=weather),
            *_domain_candidates("shopping", constraints=constraints, intent=tail_intent, weather=weather),
        ],
        constraints=constraints,
        preferred_subtypes=(
            *_preferred_entertainment_subtypes(constraints),
            *_preferred_shopping_subtypes(constraints),
        ),
        intent=tail_intent,
        weather=weather,
        preferred_area_id=home_area_id,
        prefer_low_risk=True,
        prefer_other_area=True,
    )

    variants = [
        ("same_area_low_risk", same_area_tour, same_area_food, same_area_tail),
        ("cross_area_low_risk", cross_area_tour, cross_area_food, cross_area_tail),
        ("budget_compact", same_area_tour[1:] + same_area_tour[:1], same_area_food[1:] + same_area_food[:1], same_area_tail[1:] + same_area_tail[:1]),
        ("experience_mix", cross_area_tour[1:] + same_area_tour, same_area_food, cross_area_tail[1:] + same_area_tail),
    ]

    cards: list[PlanCard] = []
    used_signatures: set[tuple[str | None, ...]] = set()
    for index, (mode, tour_items, food_items, tail_items) in enumerate(variants, start=1):
        activity = _first_unused(tour_items, used_signatures, position=0)
        restaurant = _first_unused(food_items, used_signatures, position=1)
        tail = _first_unused(tail_items, used_signatures, position=2)
        if activity is None or restaurant is None:
            continue

        card = _build_catalog_plan(
            activity_entity=activity,
            restaurant_entity=restaurant,
            tail_entity=tail,
            constraints=constraints,
            profile=profile,
            weather=weather,
            variant_rank=index,
            mode=mode,
        )
        signature = tuple(stop.entity_id for stop in card.stops[:3])
        used_signatures.add(signature)
        cards.append(card)

    return cards


def _domain_candidates(
    domain: str,
    *,
    constraints: TaskConstraints,
    intent: str | None,
    weather: dict,
) -> list[dict]:
    records = [
        item
        for item in extreme_mock_catalog.domain_records(domain)
        if intent is None or intent in item.get("evaluation_intents", [])
    ]
    if not records:
        records = extreme_mock_catalog.domain_records(domain)
    if constraints.indoor_preference != IndoorPreference.NO_PREFERENCE:
        filtered = _filter_indoor(records, constraints.indoor_preference)
        records = filtered or records
    records = _filter_by_start_time(records, constraints.start_time_preference)
    if weather.get("condition") not in {"sunny", "cloudy", "night_clear", "weekend_peak"}:
        matched = [item for item in records if weather.get("condition") in item.get("weather_fit", [])]
        records = matched or records
    return records[:320]


def _rank_entities(
    items: list[dict],
    *,
    constraints: TaskConstraints,
    preferred_subtypes: tuple[str, ...],
    intent: str | None,
    weather: dict,
    preferred_area_id: str,
    prefer_low_risk: bool,
    prefer_other_area: bool = False,
) -> list[dict]:
    ranked = sorted(
        items,
        key=lambda item: (
            -_score_entity_for_plan(
                item,
                constraints=constraints,
                preferred_subtypes=preferred_subtypes,
                intent=intent,
                weather=weather,
                preferred_area_id=preferred_area_id,
                prefer_low_risk=prefer_low_risk,
                prefer_other_area=prefer_other_area,
            ),
            item.get("entity_id", ""),
        ),
    )
    return _spread_ranked_entities(ranked)[:12]


def _score_entity_for_plan(
    item: dict,
    *,
    constraints: TaskConstraints,
    preferred_subtypes: tuple[str, ...],
    intent: str | None,
    weather: dict,
    preferred_area_id: str,
    prefer_low_risk: bool,
    prefer_other_area: bool,
) -> int:
    score = int(item.get("popularity_score", 50))
    score -= int(item.get("deceptive_score", 0)) // 3
    if item.get("subtype") in preferred_subtypes:
        score += 24 - preferred_subtypes.index(item.get("subtype")) * 4
    if intent and intent in item.get("evaluation_intents", []):
        score += 20
    if item.get("area_id") == preferred_area_id:
        score += -12 if prefer_other_area else 18
    elif prefer_other_area:
        score += 14
    if constraints.indoor_preference != IndoorPreference.NO_PREFERENCE:
        desired_flag = constraints.indoor_preference == IndoorPreference.INDOOR
        if bool(item.get("is_indoor", False)) == desired_flag:
            score += 12
    if constraints.start_time_preference is not None and _entity_matches_start_time(item, constraints.start_time_preference):
        score += 8
    if weather.get("condition") in item.get("weather_fit", []):
        score += 8
    if prefer_low_risk:
        score -= _entity_risk_penalty(item)
    score -= _budget_penalty(item, constraints.budget_band)
    return score


def _spread_ranked_entities(items: list[dict]) -> list[dict]:
    selected: list[dict] = []
    seen_shapes: set[tuple[str, str, str]] = set()
    for item in items:
        shape = (
            item.get("area_id", ""),
            item.get("subtype", ""),
            _entity_suffix(item.get("entity_id", "")),
        )
        if shape in seen_shapes:
            continue
        seen_shapes.add(shape)
        selected.append(item)
    selected.extend(item for item in items if item not in selected)
    return selected


def _first_unused(
    items: list[dict],
    used_signatures: set[tuple[str | None, ...]],
    *,
    position: int,
) -> dict | None:
    used_ids = {signature[position] for signature in used_signatures if len(signature) > position}
    for item in items:
        if item.get("entity_id") not in used_ids:
            return item
    return items[0] if items else None


def _select_bundles(
    combo_type: str,
    constraints: TaskConstraints,
    profile: dict,
    partial_plan_locks: PartialPlanLocks,
    *,
    limit: int,
    prefer_same_area: bool,
) -> list[dict]:
    audience_value = profile["audience"]
    home_area_id = profile["home_area_id"]

    bundles = [
        bundle
        for bundle in extreme_mock_catalog.scenario_bundles
        if bundle["combo_type"] == combo_type
    ]

    bundles.sort(
        key=lambda bundle: (
            -_score_bundle_for_constraints(
                bundle=bundle,
                constraints=constraints,
                chosen_profile=profile,
                prefer_same_area=prefer_same_area,
                home_area_id=home_area_id,
                audience_value=audience_value,
            ),
            bundle["bundle_id"],
        )
    )

    selected: list[dict] = []
    for bundle in bundles:
        if not _bundle_matches_partial_locks(bundle, partial_plan_locks):
            continue
        selected.append(bundle)
        if len(selected) >= limit:
            break
    return selected


def _score_bundle_for_constraints(
    *,
    bundle: dict,
    constraints: TaskConstraints,
    chosen_profile: dict,
    prefer_same_area: bool,
    home_area_id: str,
    audience_value: str,
) -> int:
    bundle_profile = _bundle_profile(bundle)
    entity_map = _bundle_entities(bundle)
    score = 0

    if bundle_profile["profile_id"] == chosen_profile["profile_id"]:
        score += 40
    elif bundle_profile["audience"] == audience_value:
        score += 14

    if (bundle["anchor_area_id"] == home_area_id) == prefer_same_area:
        score += 10

    score += _score_bundle_duration(entity_map, constraints.duration_preference)
    score += _score_bundle_start_time(entity_map, constraints.start_time_preference)
    score += _score_bundle_focus(entity_map, constraints.plan_focus)

    if constraints.indoor_preference != IndoorPreference.NO_PREFERENCE:
        desired_flag = constraints.indoor_preference == IndoorPreference.INDOOR
        indoor_matches = sum(
            1 for entity in entity_map.values() if bool(entity.get("is_indoor", False)) == desired_flag
        )
        score += indoor_matches * 3

    if constraints.party_size is not None:
        score += max(0, 12 - abs(int(bundle_profile["party_size"]) - constraints.party_size) * 3)

    return score


def _bundle_matches_partial_locks(bundle: dict, partial_plan_locks: PartialPlanLocks) -> bool:
    entity_map = _bundle_entities(bundle)
    activity_entity = entity_map.get("tour")
    food_entity = entity_map.get("food")

    if (
        partial_plan_locks.locked_activity_name
        and activity_entity is not None
        and activity_entity["name"] != partial_plan_locks.locked_activity_name
    ):
        return False

    if (
        partial_plan_locks.locked_restaurant_name
        and food_entity is not None
        and food_entity["name"] != partial_plan_locks.locked_restaurant_name
    ):
        return False

    if (
        partial_plan_locks.avoid_activity_names
        and activity_entity is not None
        and activity_entity["name"] in partial_plan_locks.avoid_activity_names
    ):
        return False

    if (
        partial_plan_locks.avoid_restaurant_names
        and food_entity is not None
        and food_entity["name"] in partial_plan_locks.avoid_restaurant_names
    ):
        return False

    return True


def _bundle_profile(bundle: dict) -> dict:
    profile = extreme_mock_catalog.get_entity(bundle["profile_id"])
    if profile is None:
        raise KeyError(f"Unknown profile: {bundle['profile_id']}")
    return profile


def _bundle_weather(bundle: dict) -> dict:
    weather = extreme_mock_catalog.get_entity(bundle["weather_id"])
    if weather is None:
        raise KeyError(f"Unknown weather: {bundle['weather_id']}")
    return weather


def _bundle_entities(bundle: dict) -> dict[str, dict]:
    entity_map: dict[str, dict] = {}
    for node in bundle["chain"]:
        entity = extreme_mock_catalog.get_entity(node["entity_id"])
        if entity is not None:
            entity_map[node["domain"]] = entity
    return entity_map


def _build_plan_from_bundle(
    *,
    bundle: dict,
    profile: dict,
    weather: dict,
    constraints: TaskConstraints,
    variant_rank: int,
    is_fallback_variant: bool,
) -> PlanCard | None:
    entity_map = _bundle_entities(bundle)
    tour_entity = entity_map.get("tour")
    food_entity = entity_map.get("food")
    entertainment_entity = entity_map.get("entertainment")
    shopping_entity = entity_map.get("shopping")
    stay_entity = entity_map.get("stay")
    if tour_entity is None or food_entity is None:
        return None

    stops = [
        _to_stop(kind="activity", entity=tour_entity),
        _to_stop(kind="restaurant", entity=food_entity),
    ]

    tail_stop = _pick_tail_stop_for_constraints(
        constraints=constraints,
        entertainment_entity=entertainment_entity,
        shopping_entity=shopping_entity,
    )
    if tail_stop is not None and not (
        constraints.duration_preference == DurationPreference.SHORT
        and constraints.start_time_preference != StartTimePreference.LATE_NIGHT
    ):
        stops.append(tail_stop)

    if (
        constraints.duration_preference == DurationPreference.FULL_DAY
        and constraints.budget_band == BudgetBand.MID_HIGH
        and stay_entity is not None
    ):
        stops.append(_to_stop(kind="stay", entity=stay_entity))
    elif (
        constraints.duration_preference == DurationPreference.NIGHT
        and entertainment_entity is not None
        and not any(stop.entity_id == entertainment_entity["entity_id"] for stop in stops)
    ):
        stops.append(_to_stop(kind="entertainment", entity=entertainment_entity))

    total_cost = sum(_stop_cost(stop) for stop in stops)
    route_distance = _bundle_distance(bundle)
    weather_penalty = weather["travel_penalty"] if not all(stop.is_indoor for stop in stops) else 0.0
    fallback_penalty = 1.2 if is_fallback_variant else 0.0
    total_distance = round(route_distance + weather_penalty * 3 + fallback_penalty, 1)

    summary = _build_summary(stops, weather, is_fallback_variant)
    route_fit_label = _build_route_fit_label(total_distance, weather, is_fallback_variant)
    budget_band = _cost_to_budget_band(total_cost).value
    title = _build_title(stops, is_fallback_variant, variant_rank)

    return PlanCard(
        plan_id=f"{bundle['bundle_id']}__{'fallback' if is_fallback_variant else 'main'}_{variant_rank}",
        title=title,
        display_title=title,
        summary=summary,
        target_group=constraints.audience.value,
        budget_band=budget_band,
        estimated_total_cost=total_cost,
        total_distance_km=total_distance,
        distance_scope=_distance_scope(constraints),
        route_fit_label=route_fit_label,
        origin_notes=_origin_notes(constraints),
        reasons=[],
        stops=stops,
        source_bundle_id=bundle["bundle_id"],
        source_profile_id=bundle["profile_id"],
        weather_id=weather["weather_id"],
        combo_type=bundle["combo_type"],
        active_exception_rule_ids=(
            [] if is_fallback_variant else bundle["active_exception_rule_ids"]
        ),
    )


def _to_stop(kind: str, entity: dict) -> PlanStop:
    return PlanStop(
        kind=kind,
        name=_display_name(entity["name"]),
        area=entity.get("area_name", entity.get("to_area_name", "")),
        duration_minutes=int(entity.get("duration_minutes", entity.get("eta_minutes", 20))),
        price_band=entity.get("price_band", "mid"),
        is_indoor=bool(entity.get("is_indoor", False)),
        entity_id=entity["entity_id"],
        source_domain=entity["domain"],
        subtype=entity["subtype"],
    )


def _bundle_distance(bundle: dict) -> float:
    distance = 0.0
    for route in bundle["route_chain"]:
        route_entity = extreme_mock_catalog.get_entity(route["entity_id"])
        if route_entity is not None:
            distance += float(route_entity["distance_km"])
    return round(distance, 1)


def _stop_cost(stop: PlanStop) -> int:
    entity = extreme_mock_catalog.get_entity(stop.entity_id or "")
    if entity is None:
        return 0
    return int(entity.get("average_cost_per_person", entity.get("estimated_cost", 0)))


def _build_summary(stops: list[PlanStop], weather: dict, is_fallback_variant: bool) -> str:
    stop_names = " -> ".join(stop.name for stop in stops[:3])
    weather_note = "天气平稳" if weather["outdoor_penalty"] < 0.2 else "天气扰动较强"
    if is_fallback_variant:
        return f"{stop_names}，作为稳定备选链路更保守，{weather_note}。"
    return f"{stop_names}，这是当前筛出来最完整的一条可执行链路，{weather_note}。"


def _build_route_fit_label(total_distance: float, weather: dict, is_fallback_variant: bool) -> str:
    if is_fallback_variant:
        return "跨商圈但可接受，作为保守备选更稳"
    if total_distance <= 6:
        return "同商圈顺路"
    if weather["travel_penalty"] > 0.2:
        return "天气扰动下仍可接受"
    return "跨商圈但可接受"


def _build_title(stops: list[PlanStop], is_fallback_variant: bool, variant_rank: int) -> str:
    base = f"{stops[0].name} + {stops[1].name}"
    if len(stops) >= 3:
        base = f"{base} + {stops[2].name}"
    if is_fallback_variant:
        return f"{base} 备选 {variant_rank}"
    return base


def _profile_matches_duration(profile: dict, duration_preference: DurationPreference) -> bool:
    focus_intents = profile.get("focus_intents", [])
    if duration_preference == DurationPreference.SHORT:
        return any("half_day" in intent or "quiet" in intent for intent in focus_intents)
    if duration_preference == DurationPreference.HALF_DAY:
        return any("half_day" in intent for intent in focus_intents)
    if duration_preference == DurationPreference.FULL_DAY:
        return any("full_day" in intent or "overnight" in intent for intent in focus_intents)
    if duration_preference == DurationPreference.NIGHT:
        return any("night" in intent for intent in focus_intents)
    return False


def _profile_focus_score(profile: dict, plan_focus: PlanFocus) -> int:
    focus_intents = profile.get("focus_intents", [])
    if plan_focus == PlanFocus.EAT_CHAT:
        return 8 if any("chat" in intent for intent in focus_intents) else 0
    if plan_focus == PlanFocus.ART_CULTURE:
        return 8 if any("art" in intent for intent in focus_intents) else 0
    if plan_focus == PlanFocus.INDOOR_PLAY:
        return 8 if any("night_group" in intent or "hands_on" in intent for intent in focus_intents) else 0
    if plan_focus == PlanFocus.WALK_AND_SHOP:
        return 8 if any("walk" in intent or "gift" in intent for intent in focus_intents) else 0
    return 0


def _score_bundle_duration(entity_map: dict[str, dict], duration_preference: DurationPreference | None) -> int:
    if duration_preference is None:
        return 0
    target_minutes = {
        DurationPreference.SHORT: 180,
        DurationPreference.HALF_DAY: 300,
        DurationPreference.FULL_DAY: 480,
        DurationPreference.NIGHT: 240,
    }[duration_preference]
    actual_minutes = sum(int(entity.get("duration_minutes", 0)) for entity in entity_map.values())
    diff = abs(actual_minutes - target_minutes)
    if diff <= 45:
        return 18
    if diff <= 90:
        return 12
    if diff <= 150:
        return 7
    return 2


def _score_bundle_start_time(
    entity_map: dict[str, dict],
    start_time_preference: StartTimePreference | None,
) -> int:
    if start_time_preference is None:
        return 0

    matched_count = sum(
        1
        for entity in entity_map.values()
        if _entity_matches_start_time(entity, start_time_preference)
    )
    return matched_count * 6


def _score_bundle_focus(entity_map: dict[str, dict], plan_focus: PlanFocus | None) -> int:
    if plan_focus is None:
        return 0
    score = 0
    tour_entity = entity_map.get("tour")
    food_entity = entity_map.get("food")
    entertainment_entity = entity_map.get("entertainment")
    shopping_entity = entity_map.get("shopping")

    if tour_entity is not None and tour_entity.get("subtype") in FOCUS_TOUR_SUBTYPES[plan_focus]:
        score += 8
    if food_entity is not None and food_entity.get("subtype") in FOCUS_FOOD_SUBTYPES[plan_focus]:
        score += 8
    if entertainment_entity is not None and entertainment_entity.get("subtype") in FOCUS_ENTERTAINMENT_SUBTYPES[plan_focus]:
        score += 10
    if shopping_entity is not None and shopping_entity.get("subtype") in FOCUS_SHOPPING_SUBTYPES[plan_focus]:
        score += 6
    return score


def _pick_tail_stop_for_constraints(
    *,
    constraints: TaskConstraints,
    entertainment_entity: dict | None,
    shopping_entity: dict | None,
) -> PlanStop | None:
    if constraints.plan_focus in {PlanFocus.WALK_AND_SHOP, PlanFocus.ART_CULTURE} and shopping_entity is not None:
        return _to_stop(kind="shopping", entity=shopping_entity)
    if entertainment_entity is not None:
        return _to_stop(kind="entertainment", entity=entertainment_entity)
    if shopping_entity is not None:
        return _to_stop(kind="shopping", entity=shopping_entity)
    return None


def _entity_matches_start_time(
    entity: dict,
    start_time_preference: StartTimePreference,
) -> bool:
    open_hours = entity.get("open_hours") or []
    if not open_hours:
        return True

    target_minutes = {
        StartTimePreference.MIDDAY: 12 * 60,
        StartTimePreference.AFTERNOON: 15 * 60,
        StartTimePreference.EVENING: 19 * 60,
        StartTimePreference.LATE_NIGHT: 21 * 60 + 30,
    }[start_time_preference]

    for raw_window in open_hours:
        parsed = _parse_open_window(raw_window)
        if parsed is None:
            continue
        start_minutes, end_minutes = parsed
        if start_minutes <= target_minutes <= end_minutes:
            return True
    return False


def _parse_open_window(raw_window: str) -> tuple[int, int] | None:
    parts = raw_window.split("-")
    if len(parts) != 2:
        return None

    start = _parse_clock_to_minutes(parts[0])
    end = _parse_clock_to_minutes(parts[1])
    if start is None or end is None:
        return None
    return start, end


def _parse_clock_to_minutes(raw_value: str) -> int | None:
    pieces = raw_value.strip().split(":")
    if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
        return None

    hour = int(pieces[0])
    minute = int(pieces[1])
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def _build_partial_lock_variants(
    *,
    constraints: TaskConstraints,
    partial_plan_locks: PartialPlanLocks,
    profile: dict,
    weather: dict,
) -> list[PlanCard]:
    candidates: list[PlanCard] = []

    if partial_plan_locks.locked_restaurant_name:
        restaurant = _find_entity_by_name("food", partial_plan_locks.locked_restaurant_name)
        if restaurant is not None:
            activity_items = _filter_indoor(
                extreme_mock_catalog.search_entities(
                    "tour",
                    area_id=restaurant["area_id"],
                    intent=AUDIENCE_PRIMARY_INTENT[constraints.audience],
                    limit=10,
                ),
                constraints.indoor_preference,
            )
            for index, activity in enumerate(activity_items, start=1):
                if partial_plan_locks.avoid_activity_names and activity["name"] in partial_plan_locks.avoid_activity_names:
                    continue
                if partial_plan_locks.locked_activity_name and activity["name"] != partial_plan_locks.locked_activity_name:
                    continue
                candidate = _build_synthetic_plan(
                    activity_entity=activity,
                    restaurant_entity=restaurant,
                    constraints=constraints,
                    profile=profile,
                    weather=weather,
                    variant_rank=index,
                    mode="activity_only",
                )
                if candidate is not None:
                    candidates.append(candidate)
                if len(candidates) >= 2:
                    break

    if partial_plan_locks.locked_activity_name:
        activity = _find_entity_by_name("tour", partial_plan_locks.locked_activity_name)
        if activity is not None:
            restaurant_items = _filter_indoor(
                extreme_mock_catalog.search_entities(
                    "food",
                    area_id=activity["area_id"],
                    intent=AUDIENCE_FOOD_INTENT[constraints.audience],
                    limit=10,
                ),
                constraints.indoor_preference,
            )
            for index, restaurant in enumerate(restaurant_items, start=1):
                if partial_plan_locks.avoid_restaurant_names and restaurant["name"] in partial_plan_locks.avoid_restaurant_names:
                    continue
                if partial_plan_locks.locked_restaurant_name and restaurant["name"] != partial_plan_locks.locked_restaurant_name:
                    continue
                candidate = _build_synthetic_plan(
                    activity_entity=activity,
                    restaurant_entity=restaurant,
                    constraints=constraints,
                    profile=profile,
                    weather=weather,
                    variant_rank=index,
                    mode="restaurant_only",
                )
                if candidate is not None:
                    candidates.append(candidate)
                if len(candidates) >= 4:
                    break

    return candidates


def _build_synthetic_plan(
    *,
    activity_entity: dict,
    restaurant_entity: dict,
    constraints: TaskConstraints,
    profile: dict,
    weather: dict,
    variant_rank: int,
    mode: str,
) -> PlanCard | None:
    stops = [
        _to_stop(kind="activity", entity=activity_entity),
        _to_stop(kind="restaurant", entity=restaurant_entity),
    ]
    tail_entity = _pick_tail_entity(
        constraints=constraints,
        profile=profile,
        area_id=activity_entity["area_id"],
    )
    if tail_entity is not None:
        tail_kind = "entertainment" if tail_entity["domain"] == "entertainment" else "shopping"
        stops.append(_to_stop(kind=tail_kind, entity=tail_entity))

    total_cost = sum(_stop_cost(stop) for stop in stops)
    total_distance = round(3.4 + variant_rank * 0.6 + weather["travel_penalty"] * 2, 1)
    route_fit_label = "同商圈顺路" if total_distance <= 4.2 else "跨商圈但可接受"

    return PlanCard(
        plan_id=f"synthetic_{mode}_{activity_entity['entity_id']}__{restaurant_entity['entity_id']}__{variant_rank}",
        title=_build_title(stops, is_fallback_variant=False, variant_rank=variant_rank),
        display_title=_build_title(stops, is_fallback_variant=False, variant_rank=variant_rank),
        summary=f"按局部重排规则保留已锁节点，重新拼出一版 {mode} 方案。",
        target_group=constraints.audience.value,
        budget_band=_cost_to_budget_band(total_cost).value,
        estimated_total_cost=total_cost,
        total_distance_km=total_distance,
        distance_scope=_distance_scope(constraints),
        route_fit_label=route_fit_label,
        origin_notes=_origin_notes(constraints),
        reasons=[],
        stops=stops,
        source_bundle_id=f"synthetic_{mode}",
        source_profile_id=profile["profile_id"],
        weather_id=weather["weather_id"],
        combo_type="all_green",
        active_exception_rule_ids=[],
    )


def _pick_tail_entity(
    *,
    constraints: TaskConstraints,
    profile: dict,
    area_id: str,
) -> dict | None:
    if constraints.audience == Audience.FRIENDS:
        items = _filter_indoor(
            extreme_mock_catalog.search_entities(
                "entertainment",
                area_id=area_id,
                intent=AUDIENCE_TAIL_INTENT[constraints.audience],
                limit=6,
            ),
            constraints.indoor_preference,
        )
        return items[0] if items else None

    items = extreme_mock_catalog.search_entities(
        "shopping",
        area_id=area_id,
        intent=AUDIENCE_TAIL_INTENT[constraints.audience],
        limit=6,
    )
    return items[0] if items else None


def _find_entity_by_name(domain: str, entity_name: str) -> dict | None:
    for item in extreme_mock_catalog.domain_records(domain):
        if item.get("name") == entity_name or _display_name(item.get("name", "")) == entity_name:
            return item
    return None


def _cost_to_budget_band(total_cost: int) -> BudgetBand:
    if total_cost <= 240:
        return BudgetBand.LOW
    if total_cost <= 420:
        return BudgetBand.MID
    return BudgetBand.MID_HIGH


# These display helpers intentionally override the legacy name-concat builders above.
def _build_catalog_plan(
    *,
    activity_entity: dict,
    restaurant_entity: dict,
    tail_entity: dict | None,
    constraints: TaskConstraints,
    profile: dict,
    weather: dict,
    variant_rank: int,
    mode: str,
) -> PlanCard:
    stops = [
        _to_stop(kind="activity", entity=activity_entity),
        _to_stop(kind="restaurant", entity=restaurant_entity),
    ]
    if tail_entity is not None and not (
        constraints.duration_preference == DurationPreference.SHORT
        and constraints.start_time_preference != StartTimePreference.LATE_NIGHT
    ):
        tail_kind = "entertainment" if tail_entity["domain"] == "entertainment" else "shopping"
        stops.append(_to_stop(kind=tail_kind, entity=tail_entity))

    total_cost = sum(_stop_cost(stop) for stop in stops)
    total_distance = _estimate_stop_distance(stops, weather)
    is_fallback = mode != "same_area_low_risk"

    source_id = f"catalog_{mode}_{activity_entity['entity_id']}__{restaurant_entity['entity_id']}"

    return PlanCard(
        plan_id=f"{source_id}_{variant_rank}",
        title=_build_title(stops, is_fallback_variant=is_fallback, variant_rank=variant_rank),
        display_title=_build_title(stops, is_fallback_variant=is_fallback, variant_rank=variant_rank),
        summary=_build_summary(stops, weather, is_fallback_variant=is_fallback),
        target_group=constraints.audience.value,
        budget_band=_cost_to_budget_band(total_cost).value,
        estimated_total_cost=total_cost,
        total_distance_km=total_distance,
        distance_scope=_distance_scope(constraints),
        route_fit_label=_build_route_fit_label(total_distance, weather, is_fallback),
        origin_notes=_origin_notes(constraints),
        reasons=[],
        stops=stops,
        source_bundle_id=source_id,
        source_profile_id=profile["profile_id"],
        weather_id=weather["weather_id"],
        combo_type="all_green",
        active_exception_rule_ids=[],
    )


def _build_summary(stops: list[PlanStop], weather: dict, is_fallback_variant: bool) -> str:
    weather_note = "天气稳定" if weather["outdoor_penalty"] < 0.2 else "天气需要留出缓冲"
    risk_note = _plan_risk_note(stops)
    theme = _route_theme(stops)
    if is_fallback_variant:
        return f"{theme}，作为备选保留了不同路线形态；{weather_note}，{risk_note}。"
    return f"{theme}，节奏更适合当前同行人群；{weather_note}，{risk_note}。"


def _build_route_fit_label(total_distance: float, weather: dict, is_fallback_variant: bool) -> str:
    if is_fallback_variant:
        return "跨商圈但可作为备选"
    if total_distance <= 6:
        return "同商圈顺路"
    if weather["travel_penalty"] > 0.2:
        return "路线可接受，需预留天气缓冲"
    return "跨商圈但可接受"


def _build_title(stops: list[PlanStop], is_fallback_variant: bool, variant_rank: int) -> str:
    area_count = len({stop.area for stop in stops if stop.area})
    indoor_count = sum(1 for stop in stops if stop.is_indoor)
    subtype_labels = [_subtype_label(stop) for stop in stops[:3]]
    route_shape = "同商圈串联" if area_count <= 1 else "跨商圈串联"
    weather_shape = "室内优先" if indoor_count >= max(2, len(stops) - 1) else "轻户外"
    anchor = _display_name(stops[0].name) if stops else "本地"
    tail_theme = subtype_labels[-1] if subtype_labels else "混合体验"
    base = f"{weather_shape} · {route_shape} · {tail_theme} · 从 {anchor} 开始"
    if is_fallback_variant:
        return f"备选 {variant_rank} · {base}"
    return base


def _route_theme(stops: list[PlanStop]) -> str:
    labels = [_subtype_label(stop) for stop in stops[:3]]
    if not labels:
        return "轻量本地安排"
    unique_labels = list(dict.fromkeys(labels))
    if len(unique_labels) == 1:
        return f"{unique_labels[0]}为主的紧凑路线"
    return "、".join(unique_labels[:3]) + "组合路线"


def _distance_scope(constraints: TaskConstraints) -> str:
    return "origin_aware" if constraints.origin_hint else "route_inner"


def _origin_notes(constraints: TaskConstraints) -> list[str]:
    if constraints.origin_hint:
        return [f"已参考出发地：{constraints.origin_hint}。"]
    return ["未提供出发地，当前仅按商圈内动线、预算和天气筛选。"]


def _display_name(name: str) -> str:
    return re.sub(r"\d+$", "", name).strip()


def _subtype_label(stop: PlanStop) -> str:
    label_map = {
        "activity": "玩乐",
        "venue": "场馆",
        "scenic": "逛景点",
        "exhibition": "看展",
        "theme_park": "主题乐园",
        "restaurant": "正餐",
        "snack": "小吃",
        "cafe_dessert": "咖啡甜品",
        "late_night": "夜宵",
        "escape_room": "密室",
        "script_kill": "剧本杀",
        "board_game": "桌游",
        "ktv": "KTV",
        "arcade": "电玩",
        "diy": "手作",
        "mall": "商场",
        "gift": "伴手礼",
        "specialty": "特色店",
        "supermarket": "超市",
        "hotel": "酒店",
        "homestay": "民宿",
        "hourly_room": "休息点",
    }
    return label_map.get(stop.subtype or "", stop.kind)


def _plan_risk_note(stops: list[PlanStop]) -> str:
    penalties = [
        _entity_risk_penalty(entity)
        for stop in stops
        if (entity := extreme_mock_catalog.get_entity(stop.entity_id or "")) is not None
    ]
    if not penalties:
        return "当前风险数据还不够完整"
    max_penalty = max(penalties)
    if max_penalty <= 8:
        return "隐藏风险较低"
    if max_penalty <= 18:
        return "隐藏风险可控"
    return "隐藏风险需要提前确认"


def _estimate_stop_distance(stops: list[PlanStop], weather: dict) -> float:
    if len(stops) < 2:
        return 0.0

    distance = 0.0
    for previous, current in zip(stops, stops[1:]):
        previous_entity = extreme_mock_catalog.get_entity(previous.entity_id or "")
        current_entity = extreme_mock_catalog.get_entity(current.entity_id or "")
        previous_area = previous_entity.get("area_id") if previous_entity else None
        current_area = current_entity.get("area_id") if current_entity else None
        distance += _distance_between_areas(previous_area, current_area)

    if not all(stop.is_indoor for stop in stops):
        distance += float(weather.get("travel_penalty", 0.0)) * 2
    return round(distance, 1)


def _distance_between_areas(from_area_id: str | None, to_area_id: str | None) -> float:
    if not from_area_id or not to_area_id:
        return 2.0
    if from_area_id == to_area_id:
        return 1.6

    matching_routes = [
        route
        for route in extreme_mock_catalog.travel
        if route.get("from_area_id") == from_area_id
        and route.get("to_area_id") == to_area_id
        and route.get("is_feasible")
    ]
    if matching_routes:
        return min(float(route.get("distance_km", 4.0)) for route in matching_routes)
    return 8.5


def _entity_risk_penalty(item: dict) -> int:
    severity_weight = {"critical": 8, "high": 5, "mid": 2, "low": 1}
    penalty = 0
    for trap in item.get("trap_details", []):
        penalty += severity_weight.get(str(trap.get("severity", "")).lower(), 2)

    flags = item.get("booking_flags") or {}
    if flags.get("high_risk_confirmation_needed"):
        penalty += 10
    if flags.get("requires_reservation") and not flags.get("supports_online_hold"):
        penalty += 6
    return penalty


def _budget_penalty(item: dict, desired_budget_band: BudgetBand) -> int:
    price_band = item.get("price_band", "mid")
    order = {
        "low": 0,
        "mid": 1,
        "mid_high": 2,
        "high": 3,
    }
    desired = order.get(desired_budget_band.value, 1)
    actual = order.get(price_band, 1)
    return abs(actual - desired) * 6


def _entity_suffix(entity_id: str) -> str:
    match = re.search(r"_(\d+)$", entity_id)
    return match.group(1) if match else ""


def _dedupe_candidates(candidates: list[PlanCard]) -> list[PlanCard]:
    selected: list[PlanCard] = []
    seen_signatures: set[tuple[str | None, ...]] = set()
    seen_shapes: set[tuple[tuple[str | None, str | None, str], ...]] = set()

    for candidate in candidates:
        signature = tuple(stop.entity_id for stop in candidate.stops)
        if signature in seen_signatures:
            continue
        shape = tuple(
            (stop.source_domain, stop.subtype, _entity_suffix(stop.entity_id or ""))
            for stop in candidate.stops[:3]
        )
        if shape in seen_shapes:
            continue
        if selected and max(_shared_stop_count(candidate, other) for other in selected) > 1:
            continue
        seen_signatures.add(signature)
        seen_shapes.add(shape)
        selected.append(candidate)

    if len(selected) >= 2:
        return selected

    for candidate in candidates:
        if candidate not in selected:
            selected.append(candidate)
        if len(selected) >= 2:
            break
    return selected


def _shared_stop_count(left: PlanCard, right: PlanCard) -> int:
    left_ids = {stop.entity_id for stop in left.stops if stop.entity_id}
    right_ids = {stop.entity_id for stop in right.stops if stop.entity_id}
    return len(left_ids & right_ids)

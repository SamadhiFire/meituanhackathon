from __future__ import annotations

import re

from app.mock_catalog import EXTREME_MOCK_DATA_DIR, extreme_mock_catalog
from app.planner import build_candidate_plans
from app.scorer import select_scored_plans
from app.schemas import (
    Audience,
    BudgetBand,
    DurationPreference,
    IndoorPreference,
    PlanFocus,
    StartTimePreference,
    TaskConstraints,
)


def _friends_indoor_constraints() -> TaskConstraints:
    return TaskConstraints(
        audience=Audience.FRIENDS,
        party_size=4,
        duration_preference=DurationPreference.HALF_DAY,
        start_time_preference=StartTimePreference.EVENING,
        plan_focus=PlanFocus.INDOOR_PLAY,
        budget_band=BudgetBand.MID,
        indoor_preference=IndoorPreference.NO_PREFERENCE,
    )


def _shared_stop_count(left, right) -> int:
    left_ids = {stop.entity_id for stop in left.stops if stop.entity_id}
    right_ids = {stop.entity_id for stop in right.stops if stop.entity_id}
    return len(left_ids & right_ids)


def test_planning_keeps_extreme_catalog_source():
    assert extreme_mock_catalog.data_dir == EXTREME_MOCK_DATA_DIR

    artifact = build_candidate_plans("normal", _friends_indoor_constraints())
    main_plan, fallback_plan, _ = select_scored_plans(
        artifact.candidates,
        artifact.applied_constraints,
    )

    assert main_plan is not None
    assert fallback_plan is not None
    for plan in (main_plan, fallback_plan):
        for stop in plan.stops:
            assert stop.entity_id
            assert extreme_mock_catalog.get_entity(stop.entity_id) is not None


def test_main_and_fallback_are_not_near_duplicates():
    artifact = build_candidate_plans("normal", _friends_indoor_constraints())
    main_plan, fallback_plan, _ = select_scored_plans(
        artifact.candidates,
        artifact.applied_constraints,
    )

    assert main_plan is not None
    assert fallback_plan is not None
    assert _shared_stop_count(main_plan, fallback_plan) <= 1
    assert main_plan.title != fallback_plan.title


def test_friends_indoor_title_is_not_three_numbered_names():
    artifact = build_candidate_plans("normal", _friends_indoor_constraints())
    main_plan, fallback_plan, _ = select_scored_plans(
        artifact.candidates,
        artifact.applied_constraints,
    )

    assert main_plan is not None
    assert fallback_plan is not None
    combined_title = f"{main_plan.title} {fallback_plan.title}"
    assert combined_title.count(" + ") <= 2
    assert len(re.findall(r"(?<!\d)02(?!\d)", combined_title)) < 3


def test_scripted_failure_scenarios_keep_primary_combo_and_green_fallback():
    expected_combos = {
        "sold_out": "single_sold_out",
        "timeout": "single_tight",
        "hold_fail": "double_full",
        "full_chain_failure": "full_chain_failure",
    }

    for scenario_id, combo_type in expected_combos.items():
        artifact = build_candidate_plans(scenario_id, _friends_indoor_constraints())
        main_plan, fallback_plan, _ = select_scored_plans(
            artifact.candidates,
            artifact.applied_constraints,
        )

        assert main_plan is not None
        assert fallback_plan is not None
        assert main_plan.combo_type == combo_type
        assert main_plan.active_exception_rule_ids
        assert fallback_plan.combo_type == "all_green"
        assert not fallback_plan.active_exception_rule_ids

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = REPO_ROOT / "backend" / "mock_data_extreme"
SEED = 20260602


AREAS = [
    {"area_id": "wangjing", "area_name": "望京", "district": "朝阳", "lat": 40.0012, "lng": 116.4743, "style_tags": ["family", "office", "mall"]},
    {"area_id": "sanlitun", "area_name": "三里屯", "district": "朝阳", "lat": 39.9337, "lng": 116.4551, "style_tags": ["nightlife", "trendy", "date"]},
    {"area_id": "chaoyang_park", "area_name": "朝阳公园", "district": "朝阳", "lat": 39.9438, "lng": 116.4864, "style_tags": ["outdoor", "family", "date"]},
    {"area_id": "guomao", "area_name": "国贸", "district": "朝阳", "lat": 39.9147, "lng": 116.4605, "style_tags": ["business", "hotel", "premium"]},
    {"area_id": "shuangjing", "area_name": "双井", "district": "朝阳", "lat": 39.8937, "lng": 116.4618, "style_tags": ["residential", "food", "nightlife"]},
    {"area_id": "olympic_forest", "area_name": "奥森", "district": "朝阳", "lat": 40.0254, "lng": 116.3975, "style_tags": ["park", "sports", "family"]},
    {"area_id": "zhongguancun", "area_name": "中关村", "district": "海淀", "lat": 39.9839, "lng": 116.3154, "style_tags": ["campus", "tech", "mall"]},
    {"area_id": "wudaokou", "area_name": "五道口", "district": "海淀", "lat": 39.9929, "lng": 116.3378, "style_tags": ["student", "nightlife", "budget"]},
    {"area_id": "xidan", "area_name": "西单", "district": "西城", "lat": 39.9089, "lng": 116.3743, "style_tags": ["shopping", "mall", "central"]},
    {"area_id": "qianmen", "area_name": "前门", "district": "东城", "lat": 39.8997, "lng": 116.3974, "style_tags": ["tourism", "heritage", "snack"]},
    {"area_id": "houhai", "area_name": "后海", "district": "西城", "lat": 39.9424, "lng": 116.3863, "style_tags": ["nightlife", "citywalk", "music"]},
    {"area_id": "tongzhou_canal", "area_name": "通州运河", "district": "通州", "lat": 39.9027, "lng": 116.6833, "style_tags": ["family", "outdoor", "weekend"]},
    {"area_id": "universal_resort", "area_name": "环球度假区", "district": "通州", "lat": 39.8521, "lng": 116.6739, "style_tags": ["theme_park", "family", "premium"]},
    {"area_id": "lize", "area_name": "丽泽", "district": "丰台", "lat": 39.8781, "lng": 116.3218, "style_tags": ["business", "new_area", "hotel"]},
    {"area_id": "financial_street", "area_name": "金融街", "district": "西城", "lat": 39.9207, "lng": 116.3565, "style_tags": ["business", "quiet", "hotel"]},
    {"area_id": "yizhuang", "area_name": "亦庄", "district": "大兴", "lat": 39.8042, "lng": 116.5062, "style_tags": ["tech", "family", "residential"]},
    {"area_id": "wangfujing", "area_name": "王府井", "district": "东城", "lat": 39.9154, "lng": 116.4111, "style_tags": ["tourism", "shopping", "central"]},
    {"area_id": "huaxi_live", "area_name": "华熙LIVE", "district": "海淀", "lat": 39.9057, "lng": 116.2778, "style_tags": ["show", "sports", "nightlife"]},
    {"area_id": "xihongmen", "area_name": "西红门", "district": "大兴", "lat": 39.7972, "lng": 116.3274, "style_tags": ["mall", "family", "large_parking"]},
    {"area_id": "happy_valley", "area_name": "欢乐谷", "district": "朝阳", "lat": 39.8734, "lng": 116.5001, "style_tags": ["theme_park", "young", "queue"]},
    {"area_id": "songzhuang", "area_name": "宋庄", "district": "通州", "lat": 39.9781, "lng": 116.7108, "style_tags": ["art", "diy", "weekend"]},
    {"area_id": "blue_harbor", "area_name": "蓝色港湾", "district": "朝阳", "lat": 39.9485, "lng": 116.4747, "style_tags": ["date", "shopping", "pet"]},
    {"area_id": "art_798", "area_name": "798艺术区", "district": "朝阳", "lat": 39.9851, "lng": 116.4967, "style_tags": ["art", "citywalk", "cafe"]},
    {"area_id": "shougang_park", "area_name": "首钢园", "district": "石景山", "lat": 39.9127, "lng": 116.1654, "style_tags": ["industrial", "sports", "weekend"]},
]

TOUR_SUBTYPES = {
    "activity": {
        "count": 18,
        "label": "活动局",
        "themes": ["光影", "亲子", "城市", "夜游", "任务", "松弛", "运动", "慢逛"],
        "intents": ["half_day_plan", "friends_fun", "family_release", "city_relax", "light_sports"],
        "traps": ["time_window_narrow", "weather_reversal", "stroller_unfriendly", "parking_tight", "queue_spike"],
    },
    "venue": {
        "count": 18,
        "label": "体验馆",
        "themes": ["未来", "科学", "沉浸", "互动", "文化", "探索", "轻学", "城市"],
        "intents": ["rainy_indoor_backup", "museum_learning", "elder_friendly", "quiet_half_day", "child_learning"],
        "traps": ["timed_entry_only", "manual_reservation", "photo_restricted", "age_limit", "security_line"],
    },
    "scenic": {
        "count": 18,
        "label": "景点线",
        "themes": ["湖畔", "河岸", "高台", "古建", "森林", "风景", "落日", "街区"],
        "intents": ["citywalk_photo", "free_low_budget", "sunset_view", "date_walk", "tourist_must_go"],
        "traps": ["rain_cancel", "windy_exposure", "toilet_sparse", "stairs_only", "heat_exhaustion"],
    },
    "exhibition": {
        "count": 18,
        "label": "主题展",
        "themes": ["插画", "戏剧", "电影", "设计", "艺术", "国潮", "IP联名", "新媒体"],
        "intents": ["art_date", "content_driven", "rainy_backup", "quiet_half_day", "checkin_photo"],
        "traps": ["timed_ticket", "sold_out_fast", "audio_guide_extra_fee", "crowd_noise", "bag_check_delay"],
    },
    "theme_park": {
        "count": 18,
        "label": "乐园",
        "themes": ["冒险", "童话", "水上", "机械", "节庆", "光影", "巡游", "IP"],
        "intents": ["family_full_day", "birthday_celebration", "high_energy_play", "group_fun", "holiday_must_do"],
        "traps": ["weather_shutdown", "express_pass_extra_fee", "height_limit", "queue_spike", "parking_far"],
    },
}

FOOD_SUBTYPES = {
    "restaurant": {
        "count": 20,
        "label": "餐厅",
        "themes": ["清淡", "小馆", "家常", "慢炖", "创意", "热炒", "烤物", "宴请"],
        "intents": ["family_dinner", "group_meal", "clear_flavor", "business_meal", "birthday_meal"],
        "traps": ["queue_spike", "signature_sold_out", "minimum_spend", "kitchen_close_early", "coupon_unfriendly"],
    },
    "snack": {
        "count": 20,
        "label": "小吃站",
        "themes": ["胡同", "现炸", "现烤", "冰品", "小碗", "非遗", "地方", "夜市"],
        "intents": ["fast_fill_hunger", "citywalk_refuel", "local_specialty_try", "late_afternoon_add_on", "cheap_taste"],
        "traps": ["line_no_seats", "cash_only", "portion_small", "seasonal_stock_low", "delivery_none"],
    },
    "cafe_dessert": {
        "count": 20,
        "label": "咖啡甜品",
        "themes": ["安静", "烘焙", "拿铁", "手作", "书店", "花园", "奶油", "豆香"],
        "intents": ["date_chat", "remote_work", "dessert_checkin", "quiet_waiting", "post_meal_relax"],
        "traps": ["socket_sparse", "time_limit", "peak_noise", "dessert_sellout", "pet_rule_unclear"],
    },
    "late_night": {
        "count": 20,
        "label": "夜宵档",
        "themes": ["烧烤", "砂锅", "面档", "串局", "卤味", "热粥", "蒸饺", "炸物"],
        "intents": ["after_show_supper", "after_ktv_food", "night_shift_fill", "friends_nightcap", "late_arrival_meal"],
        "traps": ["close_after_2300", "only_outdoor_seat", "oil_heavy", "delivery_delay", "crowd_smoke"],
    },
}

STAY_SUBTYPES = {
    "hotel": {
        "count": 10,
        "label": "酒店",
        "themes": ["商务", "景观", "轻奢", "静音", "会展", "亲子", "中转", "高层"],
        "intents": ["overnight_recovery", "business_trip", "late_arrival", "show_after_stay", "premium_rest"],
        "traps": ["deposit_high", "no_window_room", "late_checkin_only", "parking_paid", "breakfast_extra"],
    },
    "homestay": {
        "count": 10,
        "label": "民宿",
        "themes": ["院落", "原木", "摄影", "复古", "亲宠", "观景", " loft ", "艺术"],
        "intents": ["weekend_two_day", "group_trip", "photo_style_stay", "pet_friendly_stay", "slow_weekend"],
        "traps": ["self_checkin_only", "stairs_only", "noise_from_street", "cleaning_fee_extra", "cancel_policy_strict"],
    },
    "hourly_room": {
        "count": 10,
        "label": "钟点房",
        "themes": ["午休", "补觉", "洗浴", "临停", "转场", "陪娃", "中转", "演出后"],
        "intents": ["short_rest", "parent_child_break", "delayed_checkin_buffer", "private_recharge", "flight_connection"],
        "traps": ["slot_short", "id_check_strict", "no_luggage", "soundproof_weak", "hourly_full_fast"],
    },
}

SHOPPING_SUBTYPES = {
    "mall": {
        "count": 14,
        "label": "商场",
        "themes": ["综合", "亲子", "潮流", "夜市", "地标", "折扣", "影院", "宠物友好"],
        "intents": ["one_stop_inside", "rainy_shopping_backup", "group_meeting_point", "split_bill_food_combo", "family_walk"],
        "traps": ["parking_full", "coupon_threshold", "weekend_crowd", "closing_detour", "elevator_queue"],
    },
    "specialty": {
        "count": 14,
        "label": "特产店",
        "themes": ["老字号", "地方味", "非遗", "伴手", "酱货", "茶点", "礼盒", "零食"],
        "intents": ["city_gift_buy", "tourist_local_specialty", "train_return_gift", "office_share_snack", "family_visit_gift"],
        "traps": ["gift_box_sold_out", "fragile_packaging", "bulk_only", "coupon_not_stackable", "need_preorder"],
    },
    "gift": {
        "count": 14,
        "label": "伴手礼站",
        "themes": ["生日", "情侣", "儿童", "老师", "办公室", "定制", "IP联名", "香氛"],
        "intents": ["birthday_gift", "date_gift", "child_reward", "surprise_purchase", "souvenir_pickup"],
        "traps": ["engraving_wait_long", "size_missing", "color_out_of_stock", "giftwrap_extra_fee", "exchange_hard"],
    },
    "supermarket": {
        "count": 14,
        "label": "超市",
        "themes": ["会员", "社区", "进口", "夜间", "生鲜", "精简", "大包装", "即食"],
        "intents": ["instant_supply", "picnic_restock", "night_restock", "hotel_snack_fill", "child_supply_fill"],
        "traps": ["fresh_sold_out", "delivery_delay", "queue_spike", "coupon_threshold", "heavy_bag_walk"],
    },
}

ENTERTAINMENT_SUBTYPES = {
    "escape_room": {
        "count": 12,
        "label": "密室",
        "themes": ["悬疑", "科幻", "民俗", "校园", "末日", "电影", "医院", "盗墓"],
        "intents": ["team_building", "friends_high_energy", "birthday_group", "rainy_indoor", "late_afternoon_play"],
        "traps": ["min_players", "theme_maintenance", "npc_extra_fee", "late_start_only", "fear_level_mismatch"],
    },
    "script_kill": {
        "count": 12,
        "label": "剧本杀",
        "themes": ["欢乐", "机制", "还原", "情感", "硬核", "古风", "都市", "本格"],
        "intents": ["long_session_social", "story_driven_group", "after_dinner_entertainment", "roleplay", "birthday_group"],
        "traps": ["dm_unavailable", "full_duration_long", "late_finish", "newbie_unfriendly", "cancellation_strict"],
    },
    "board_game": {
        "count": 12,
        "label": "桌游馆",
        "themes": ["轻社交", "德式", "派对", "合作", "推理", "家庭", "双人", "卡牌"],
        "intents": ["light_social", "low_budget_friends", "wait_time_fill", "rainy_backup", "mixed_skill_group"],
        "traps": ["box_missing", "table_limit", "drink_minimum", "peak_noise", "coach_extra_fee"],
    },
    "ktv": {
        "count": 12,
        "label": "KTV",
        "themes": ["夜唱", "大包", "聚会", "Live", "复古", "新歌", "学生", "商务"],
        "intents": ["night_group", "after_dinner_continue", "birthday_k_song", "late_night", "company_fun"],
        "traps": ["small_room_only", "package_not_split", "minimum_consume", "song_queue_delay", "midnight_price_jump"],
    },
    "arcade": {
        "count": 12,
        "label": "电玩",
        "themes": ["抓娃娃", "赛车", "音游", "射击", "街机", "篮球", "VR", "投篮"],
        "intents": ["high_energy_play", "date_play", "child_companion", "mall_add_on", "quick_fun"],
        "traps": ["coin_queue", "machine_maintenance", "prize_pool_low", "noise_high", "member_price_only"],
    },
    "diy": {
        "count": 12,
        "label": "DIY工坊",
        "themes": ["陶艺", "银饰", "香薰", "奶油胶", "拼豆", "手工包", "蜡烛", "木作"],
        "intents": ["date_hands_on", "parent_child_craft", "gift_making", "rainy_indoor", "slow_weekend"],
        "traps": ["class_quota_low", "drying_takeaway_late", "manual_booking_only", "tool_fee_extra", "child_age_limit"],
    },
}

WEATHER_PATTERNS = [
    {"condition": "sunny", "season": "spring", "time_bucket": "afternoon", "temperature_c": 22, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.05, "travel_penalty": 0.0},
    {"condition": "cloudy", "season": "spring", "time_bucket": "afternoon", "temperature_c": 19, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.08, "travel_penalty": 0.0},
    {"condition": "light_rain", "season": "summer", "time_bucket": "afternoon", "temperature_c": 24, "precipitation_mm": 4, "wind_level": "mid", "outdoor_penalty": 0.35, "travel_penalty": 0.12},
    {"condition": "heavy_rain", "season": "summer", "time_bucket": "evening", "temperature_c": 21, "precipitation_mm": 16, "wind_level": "high", "outdoor_penalty": 0.7, "travel_penalty": 0.3},
    {"condition": "thunderstorm", "season": "summer", "time_bucket": "evening", "temperature_c": 22, "precipitation_mm": 25, "wind_level": "high", "outdoor_penalty": 0.95, "travel_penalty": 0.45},
    {"condition": "heat_wave", "season": "summer", "time_bucket": "afternoon", "temperature_c": 35, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.42, "travel_penalty": 0.08},
    {"condition": "windy", "season": "autumn", "time_bucket": "afternoon", "temperature_c": 17, "precipitation_mm": 0, "wind_level": "high", "outdoor_penalty": 0.26, "travel_penalty": 0.05},
    {"condition": "haze", "season": "winter", "time_bucket": "afternoon", "temperature_c": 5, "precipitation_mm": 0, "wind_level": "mid", "outdoor_penalty": 0.3, "travel_penalty": 0.06},
    {"condition": "snow", "season": "winter", "time_bucket": "evening", "temperature_c": -2, "precipitation_mm": 6, "wind_level": "mid", "outdoor_penalty": 0.5, "travel_penalty": 0.25},
    {"condition": "cold_clear", "season": "winter", "time_bucket": "evening", "temperature_c": 1, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.2, "travel_penalty": 0.05},
    {"condition": "night_clear", "season": "autumn", "time_bucket": "night", "temperature_c": 13, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.1, "travel_penalty": 0.0},
    {"condition": "weekend_peak", "season": "all", "time_bucket": "night", "temperature_c": 20, "precipitation_mm": 0, "wind_level": "low", "outdoor_penalty": 0.0, "travel_penalty": 0.18},
]

PROFILE_ARCHETYPES = [
    {"audience": "family", "party_size": 3, "budget_band": "mid", "indoor_preference": "indoor", "focus": ["family_release", "child_learning", "parent_child_craft"]},
    {"audience": "family", "party_size": 4, "budget_band": "mid_high", "indoor_preference": "no_preference", "focus": ["family_full_day", "one_stop_inside", "overnight_recovery"]},
    {"audience": "friends", "party_size": 4, "budget_band": "mid", "indoor_preference": "indoor", "focus": ["friends_fun", "team_building", "after_ktv_food"]},
    {"audience": "friends", "party_size": 6, "budget_band": "low", "indoor_preference": "no_preference", "focus": ["low_budget_friends", "fast_fill_hunger", "night_group"]},
    {"audience": "couple", "party_size": 2, "budget_band": "mid", "indoor_preference": "no_preference", "focus": ["art_date", "date_chat", "date_walk"]},
    {"audience": "couple", "party_size": 2, "budget_band": "mid_high", "indoor_preference": "indoor", "focus": ["date_gift", "show_after_stay", "date_hands_on"]},
    {"audience": "solo", "party_size": 1, "budget_band": "low", "indoor_preference": "indoor", "focus": ["quiet_half_day", "remote_work", "short_rest"]},
    {"audience": "solo", "party_size": 1, "budget_band": "mid", "indoor_preference": "no_preference", "focus": ["citywalk_photo", "dessert_checkin", "quick_fun"]},
    {"audience": "business", "party_size": 2, "budget_band": "mid_high", "indoor_preference": "indoor", "focus": ["business_meal", "late_arrival", "business_trip"]},
]

GENERAL_TRAP_CHECKS = {
    "time_window_narrow": "validate_time_window_before_commit",
    "weather_reversal": "check_weather_and_alternative_indoor_plan",
    "stroller_unfriendly": "verify_stroller_access",
    "parking_tight": "check_parking_or_switch_to_subway",
    "queue_spike": "probe_realtime_queue_before_hold",
    "timed_entry_only": "lock_ticket_slot_with_time_alignment",
    "manual_reservation": "require_manual_reservation_flow",
    "photo_restricted": "avoid_photo-driven recommendation",
    "age_limit": "validate_child_age_and_height",
    "security_line": "add_buffer_for_entry_queue",
    "rain_cancel": "swap_to_indoor_or_reschedule",
    "windy_exposure": "avoid_if_weather_penalty_high",
    "toilet_sparse": "insert_break_points",
    "stairs_only": "avoid_for_stroller_or_elder_profiles",
    "heat_exhaustion": "avoid_in_heat_wave_profiles",
    "timed_ticket": "validate_remaining_ticket_slot",
    "sold_out_fast": "query_inventory_again_before_commit",
    "audio_guide_extra_fee": "include_add_on_cost",
    "crowd_noise": "downrank_for_quiet_profiles",
    "bag_check_delay": "add_entry_buffer",
    "weather_shutdown": "switch_to_non-outdoor_primary",
    "express_pass_extra_fee": "surface_total_cost_not_list_price",
    "height_limit": "validate_kid_height",
    "parking_far": "prefer_taxi_or_subway",
    "signature_sold_out": "validate_signature_stock",
    "minimum_spend": "surface_total_group_cost",
    "kitchen_close_early": "check_cutoff_before_route_lock",
    "coupon_unfriendly": "avoid_false_low_price",
    "line_no_seats": "avoid_for_elder_and_child_profiles",
    "cash_only": "warn_payment_constraint",
    "portion_small": "avoid_for_group_meal_intents",
    "seasonal_stock_low": "probe_stock_realtime",
    "delivery_none": "avoid_if_takeaway_required",
    "socket_sparse": "downrank_for_remote_work",
    "time_limit": "warn_stay_duration_limit",
    "peak_noise": "avoid_for_quiet_profiles",
    "dessert_sellout": "probe_signature_stock",
    "pet_rule_unclear": "validate_pet_policy",
    "close_after_2300": "check_night_operating_hours",
    "only_outdoor_seat": "avoid_in_rainy_weather",
    "oil_heavy": "avoid_for_clear_flavor_profiles",
    "delivery_delay": "extend_eta_and_buffer",
    "crowd_smoke": "avoid_for_child_profiles",
    "deposit_high": "surface_hold_cash_impact",
    "no_window_room": "avoid_if_profile_values_rest_quality",
    "late_checkin_only": "verify_arrival_time",
    "parking_paid": "include_parking_fee",
    "breakfast_extra": "surface_total_room_cost",
    "self_checkin_only": "require_phone_contact_before_commit",
    "noise_from_street": "downrank_for_light_sleeper",
    "cleaning_fee_extra": "surface_hidden_fee",
    "cancel_policy_strict": "surface_refund_risk",
    "slot_short": "validate_rest_duration",
    "id_check_strict": "warn_document_requirement",
    "no_luggage": "avoid_for_travel_transfer",
    "soundproof_weak": "avoid_for_private_recharge_intents",
    "hourly_full_fast": "probe_slot_availability",
    "parking_full": "switch_transport_mode",
    "coupon_threshold": "calculate_threshold_gap",
    "weekend_crowd": "add_waiting_penalty",
    "closing_detour": "validate_last_entry_time",
    "elevator_queue": "add_vertical_wait_buffer",
    "gift_box_sold_out": "probe_gift_box_stock",
    "fragile_packaging": "avoid_for_long_distance_carry",
    "bulk_only": "avoid_for_single_gift_purchase",
    "coupon_not_stackable": "avoid_false_discount",
    "need_preorder": "require_preorder_window",
    "engraving_wait_long": "surface_custom_wait_time",
    "size_missing": "validate_size_inventory",
    "color_out_of_stock": "validate_variant_inventory",
    "giftwrap_extra_fee": "surface_hidden_add_on_fee",
    "exchange_hard": "warn_non_returnable_custom_goods",
    "fresh_sold_out": "probe_fresh_inventory",
    "heavy_bag_walk": "pair_with_taxi_or_delivery",
    "min_players": "validate_party_size",
    "theme_maintenance": "switch_theme_before_commit",
    "npc_extra_fee": "surface_npc_fee",
    "late_start_only": "add_time_window_penalty",
    "fear_level_mismatch": "align_with_profile_tolerance",
    "dm_unavailable": "validate_dm_schedule",
    "full_duration_long": "avoid_if_time_budget_short",
    "late_finish": "align_with_last_mile_transport",
    "newbie_unfriendly": "avoid_for_first_time_groups",
    "drink_minimum": "surface_extra_consumption",
    "box_missing": "avoid_unstable_inventory",
    "table_limit": "validate_party_size",
    "coach_extra_fee": "surface_helper_fee",
    "small_room_only": "validate_room_capacity",
    "package_not_split": "avoid_if_split_bill_needed",
    "minimum_consume": "surface_group_budget_risk",
    "song_queue_delay": "downrank_peak_session",
    "midnight_price_jump": "warn_late_night_price",
    "coin_queue": "avoid_peak_arcade_slots",
    "machine_maintenance": "avoid_broken_machine_clusters",
    "prize_pool_low": "downrank_if_goal_is_prize",
    "noise_high": "avoid_for_quiet_profiles",
    "member_price_only": "avoid_false_promo",
    "class_quota_low": "probe_class_quota",
    "drying_takeaway_late": "warn_late_pickup",
    "tool_fee_extra": "surface_material_fee",
    "child_age_limit": "validate_child_age",
    "subway_exit_crowded": "extend_transfer_eta",
    "surge_pricing": "surface_taxi_surge",
    "route_detour": "recompute_transport_path",
    "bike_dock_empty": "validate_bike_dock_supply",
    "rain_unsuitable": "downgrade_open_air_route",
    "late_night_gap": "check_last_mile_after_midnight",
}

COMBO_TYPES = [
    ("all_green", "全顺"),
    ("single_tight", "单项紧张"),
    ("single_sold_out", "单项售罄"),
    ("double_full", "双满"),
    ("full_chain_failure", "全链路失败"),
]


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    areas = build_areas()
    weather_profiles = build_weather_profiles()
    user_profiles = build_user_profiles()

    tour_items = build_domain_items("tour", TOUR_SUBTYPES, areas)
    food_items = build_domain_items("food", FOOD_SUBTYPES, areas)
    stay_items = build_domain_items("stay", STAY_SUBTYPES, areas)
    shopping_items = build_domain_items("shopping", SHOPPING_SUBTYPES, areas)
    entertainment_items = build_domain_items("entertainment", ENTERTAINMENT_SUBTYPES, areas)
    travel_routes = build_travel_routes(areas)

    scenario_bundles, exception_rules = build_scenario_bundles(
        areas=areas,
        user_profiles=user_profiles,
        weather_profiles=weather_profiles,
        tour_items=tour_items,
        food_items=food_items,
        stay_items=stay_items,
        shopping_items=shopping_items,
        entertainment_items=entertainment_items,
        travel_routes=travel_routes,
    )

    write_json("areas.json", areas)
    write_json("weather_profiles.json", weather_profiles)
    write_json("user_profiles.json", user_profiles)
    write_json("tour_items.json", tour_items)
    write_json("food_items.json", food_items)
    write_json("stay_items.json", stay_items)
    write_json("shopping_items.json", shopping_items)
    write_json("entertainment_items.json", entertainment_items)
    write_json("travel_routes.json", travel_routes)
    write_json("inventory_exception_rules.json", exception_rules)
    write_json("scenario_bundles.json", scenario_bundles)
    write_json(
        "manifest.json",
        build_manifest(
            areas=areas,
            weather_profiles=weather_profiles,
            user_profiles=user_profiles,
            tour_items=tour_items,
            food_items=food_items,
            stay_items=stay_items,
            shopping_items=shopping_items,
            entertainment_items=entertainment_items,
            travel_routes=travel_routes,
            exception_rules=exception_rules,
            scenario_bundles=scenario_bundles,
        ),
    )


def build_areas() -> list[dict]:
    areas: list[dict] = []
    for area in AREAS:
        areas.append(
            {
                **area,
                "domain": "area",
                "business_zone": area["area_name"],
                "ring_hint": infer_ring(area["lng"]),
            }
        )
    return areas


def infer_ring(lng: float) -> str:
    if lng < 116.28:
        return "west_outer"
    if lng < 116.38:
        return "west_core"
    if lng < 116.47:
        return "central"
    if lng < 116.56:
        return "east_core"
    return "east_outer"


def build_weather_profiles() -> list[dict]:
    weather_profiles: list[dict] = []
    for index, base in enumerate(WEATHER_PATTERNS, start=1):
        for area_index, area in enumerate(AREAS):
            weather_id = f"weather_{base['condition']}_{area['area_id']}_{index:02d}"
            weather_profiles.append(
                {
                    "weather_id": weather_id,
                    "domain": "weather",
                    "condition": base["condition"],
                    "season": base["season"],
                    "time_bucket": base["time_bucket"],
                    "temperature_c": base["temperature_c"] + ((area_index % 3) - 1),
                    "precipitation_mm": base["precipitation_mm"],
                    "wind_level": base["wind_level"],
                    "outdoor_penalty": round(base["outdoor_penalty"], 2),
                    "travel_penalty": round(base["travel_penalty"], 2),
                    "area_bias_id": area["area_id"],
                    "blocked_tags": weather_blocked_tags(base["condition"]),
                    "evaluation_intents": weather_intents(base["condition"]),
                }
            )
    return weather_profiles


def weather_blocked_tags(condition: str) -> list[str]:
    mapping = {
        "sunny": ["heat_exhaustion"],
        "cloudy": [],
        "light_rain": ["rain_cancel", "only_outdoor_seat"],
        "heavy_rain": ["rain_cancel", "weather_shutdown", "rain_unsuitable"],
        "thunderstorm": ["weather_shutdown", "rain_unsuitable", "parking_tight"],
        "heat_wave": ["heat_exhaustion", "queue_spike"],
        "windy": ["windy_exposure"],
        "haze": ["outdoor_air_quality"],
        "snow": ["route_detour", "parking_tight"],
        "cold_clear": ["outdoor_cold_penalty"],
        "night_clear": ["late_night_gap"],
        "weekend_peak": ["queue_spike", "weekend_crowd", "song_queue_delay"],
    }
    return mapping.get(condition, [])


def weather_intents(condition: str) -> list[str]:
    if condition in {"light_rain", "heavy_rain", "thunderstorm", "snow"}:
        return ["rainy_indoor_backup", "one_stop_inside", "late_arrival"]
    if condition == "heat_wave":
        return ["indoor_refuge", "quick_fun", "dessert_checkin"]
    if condition == "weekend_peak":
        return ["anti_queue_screening", "low_budget_friends", "family_full_day"]
    return ["citywalk_photo", "half_day_plan", "date_walk"]


def build_user_profiles() -> list[dict]:
    profiles: list[dict] = []
    profile_index = 1
    avoid_traps = [
        ["queue_spike", "late_finish", "minimum_spend"],
        ["rain_cancel", "stairs_only", "height_limit"],
        ["crowd_noise", "oil_heavy", "package_not_split"],
        ["deposit_high", "cleaning_fee_extra", "late_night_gap"],
    ]
    for area_index, area in enumerate(AREAS):
        for archetype_index, archetype in enumerate(PROFILE_ARCHETYPES):
            profile_id = f"profile_{area['area_id']}_{profile_index:03d}"
            profiles.append(
                {
                    "profile_id": profile_id,
                    "domain": "user_profile",
                    "label": f"{area['area_name']}{archetype['audience']}画像{archetype_index + 1}",
                    "home_area_id": area["area_id"],
                    "audience": archetype["audience"],
                    "party_size": archetype["party_size"] + (area_index + archetype_index) % 2,
                    "budget_band": archetype["budget_band"],
                    "indoor_preference": archetype["indoor_preference"],
                    "focus_intents": archetype["focus"],
                    "must_avoid_trap_tags": avoid_traps[(area_index + archetype_index) % len(avoid_traps)],
                    "target_domains": ["tour", "food", "stay", "travel", "shopping", "entertainment"],
                    "risk_tolerance": ["low", "mid", "high"][(area_index + archetype_index) % 3],
                    "evaluation_intents": archetype["focus"][:],
                }
            )
            profile_index += 1
    return profiles


def build_domain_items(
    domain: str,
    subtype_config: dict[str, dict[str, object]],
    areas: list[dict],
) -> list[dict]:
    items: list[dict] = []
    for area_index, area in enumerate(areas):
        for subtype, config in subtype_config.items():
            count = int(config["count"])
            for local_index in range(1, count + 1):
                entity_id = f"{domain}_{subtype}_{area['area_id']}_{local_index:03d}"
                name = build_entity_name(
                    area_name=area["area_name"],
                    subtype_label=str(config["label"]),
                    themes=list(config["themes"]),
                    area_index=area_index,
                    local_index=local_index,
                )
                is_indoor = infer_indoor(domain, subtype, local_index)
                intents = pick_many(list(config["intents"]), area_index + local_index, 3)
                trap_tags = pick_many(list(config["traps"]), area_index * 5 + local_index, 3)
                positive_tags = build_positive_tags(domain, subtype, area["style_tags"], is_indoor)
                price_band = infer_price_band(domain, subtype, area_index, local_index)
                avg_cost = infer_average_cost(domain, subtype, price_band, local_index)
                duration = infer_duration(domain, subtype, local_index)
                trap_details = build_trap_details(entity_id, trap_tags, area["area_name"])
                weather_fit = build_weather_fit(is_indoor, subtype)
                items.append(
                    {
                        "entity_id": entity_id,
                        "domain": domain,
                        "subtype": subtype,
                        "name": name,
                        "area_id": area["area_id"],
                        "area_name": area["area_name"],
                        "district": area["district"],
                        "business_zone": area["business_zone"],
                        "geo": {
                            "lat": round(area["lat"] + (local_index % 5) * 0.0012, 6),
                            "lng": round(area["lng"] + (local_index % 7) * 0.0011, 6),
                        },
                        "price_band": price_band,
                        "average_cost_per_person": avg_cost,
                        "duration_minutes": duration,
                        "is_indoor": is_indoor,
                        "open_hours": build_open_hours(domain, subtype, local_index),
                        "weather_fit": weather_fit,
                        "evaluation_intents": intents,
                        "positive_tags": positive_tags,
                        "trap_tags": trap_tags,
                        "trap_details": trap_details,
                        "inventory_profile_id": f"inv_{entity_id}",
                        "popularity_score": 58 + ((area_index * 11 + local_index * 7) % 40),
                        "deceptive_score": 30 + ((area_index * 13 + local_index * 5) % 55),
                        "fit_profile_tags": build_fit_profile_tags(domain, subtype, area["style_tags"]),
                        "booking_flags": build_booking_flags(domain, subtype, local_index),
                        "scenario_roles": build_scenario_roles(domain, subtype),
                    }
                )
    return items


def build_entity_name(
    area_name: str,
    subtype_label: str,
    themes: list[str],
    area_index: int,
    local_index: int,
) -> str:
    theme = themes[(area_index * 7 + local_index * 3 + SEED) % len(themes)]
    return f"{area_name}{theme}{subtype_label}{local_index:02d}"


def infer_indoor(domain: str, subtype: str, local_index: int) -> bool:
    if domain == "tour":
        if subtype in {"venue", "exhibition"}:
            return True
        if subtype == "theme_park":
            return False
        return local_index % 3 != 0
    if domain in {"food", "stay", "shopping", "entertainment"}:
        if subtype == "late_night":
            return local_index % 4 != 0
        if subtype == "snack":
            return local_index % 3 == 0
        return True
    return False


def build_positive_tags(domain: str, subtype: str, area_style_tags: list[str], is_indoor: bool) -> list[str]:
    base = list(area_style_tags[:2])
    if is_indoor:
        base.append("indoor_safe")
    else:
        base.append("outdoor_open")
    if domain == "food" and subtype == "restaurant":
        base.append("group_table")
    if domain == "stay" and subtype == "hotel":
        base.append("late_checkin_support")
    if domain == "entertainment" and subtype == "ktv":
        base.append("late_night_extendable")
    return dedupe(base)


def infer_price_band(domain: str, subtype: str, area_index: int, local_index: int) -> str:
    bands = ["low", "mid", "mid_high", "high"]
    if domain == "stay":
        return bands[(area_index + local_index + 2) % len(bands)]
    if domain == "shopping" and subtype == "supermarket":
        return bands[(area_index + local_index) % 3]
    if domain == "food" and subtype == "late_night":
        return bands[(area_index + local_index) % 3]
    return bands[(area_index * 2 + local_index) % len(bands)]


def infer_average_cost(domain: str, subtype: str, price_band: str, local_index: int) -> int:
    base = {
        "low": 58,
        "mid": 118,
        "mid_high": 238,
        "high": 398,
    }[price_band]
    domain_bias = {
        "tour": 20,
        "food": 0,
        "stay": 120,
        "shopping": -10,
        "entertainment": 35,
    }[domain]
    subtype_bias = len(subtype) * 4
    return base + domain_bias + subtype_bias + (local_index % 5) * 12


def infer_duration(domain: str, subtype: str, local_index: int) -> int:
    base = {
        "tour": 110,
        "food": 65,
        "stay": 180,
        "shopping": 50,
        "entertainment": 120,
    }[domain]
    subtype_bias = len(subtype) * 3
    return base + subtype_bias + (local_index % 6) * 15


def build_trap_details(entity_id: str, trap_tags: list[str], area_name: str) -> list[dict]:
    details: list[dict] = []
    for trap_index, trap_tag in enumerate(trap_tags, start=1):
        details.append(
            {
                "trap_id": f"{entity_id}_trap_{trap_index:02d}",
                "trap_tag": trap_tag,
                "severity": ["mid", "high", "critical"][(len(trap_tag) + trap_index) % 3],
                "description": f"{area_name}场景下存在 {trap_tag} 风险，Agent 不能只看表面分数。",
                "agent_check": GENERAL_TRAP_CHECKS.get(trap_tag, "validate_hidden_risk"),
            }
        )
    return details


def build_weather_fit(is_indoor: bool, subtype: str) -> list[str]:
    if is_indoor:
        return ["sunny", "cloudy", "light_rain", "heavy_rain", "thunderstorm", "heat_wave", "windy", "haze", "snow", "cold_clear", "night_clear", "weekend_peak"]
    if subtype in {"theme_park", "scenic"}:
        return ["sunny", "cloudy", "night_clear", "windy"]
    return ["sunny", "cloudy", "light_rain", "heat_wave", "night_clear", "weekend_peak"]


def build_open_hours(domain: str, subtype: str, local_index: int) -> list[str]:
    if domain == "food" and subtype == "late_night":
        return ["18:00-02:00"]
    if domain == "stay":
        return ["00:00-24:00"]
    if domain == "shopping" and subtype == "mall":
        return ["10:00-22:00"]
    if domain == "entertainment" and subtype == "ktv":
        return ["12:00-03:00"]
    start_hour = 9 + (local_index % 2)
    end_hour = 20 + (local_index % 3)
    return [f"{start_hour:02d}:00-{end_hour:02d}:00"]


def build_fit_profile_tags(domain: str, subtype: str, area_style_tags: list[str]) -> list[str]:
    tags = [domain, subtype, *area_style_tags[:2]]
    if subtype in {"theme_park", "hotel", "mall", "ktv"}:
        tags.append("group_ready")
    if subtype in {"exhibition", "cafe_dessert", "diy"}:
        tags.append("date_ready")
    return dedupe(tags)


def build_booking_flags(domain: str, subtype: str, local_index: int) -> dict:
    return {
        "requires_reservation": subtype in {"venue", "exhibition", "theme_park", "hotel", "homestay", "escape_room", "script_kill", "diy"} or local_index % 5 == 0,
        "supports_online_hold": domain in {"tour", "food", "stay", "entertainment"},
        "supports_split_payment": domain in {"food", "shopping", "entertainment", "stay"},
        "high_risk_confirmation_needed": subtype in {"theme_park", "hotel", "homestay", "ktv"},
    }


def build_scenario_roles(domain: str, subtype: str) -> list[str]:
    roles = ["candidate_primary", "candidate_fallback", "anomaly_target", "trap_case"]
    if domain == "travel":
        roles.append("route_screening")
    if subtype in {"hotel", "ktv", "theme_park", "gift"}:
        roles.append("high_risk_decision")
    return roles


def build_travel_routes(areas: list[dict]) -> list[dict]:
    routes: list[dict] = []
    modes = ["taxi", "subway", "walking", "cycling", "mixed"]
    for from_index, from_area in enumerate(areas):
        for to_index, to_area in enumerate(areas):
            base_distance = geo_distance_km(
                from_area["lat"],
                from_area["lng"],
                to_area["lat"],
                to_area["lng"],
            )
            if from_area["area_id"] == to_area["area_id"]:
                base_distance = 1.1
            for mode_index, mode in enumerate(modes):
                entity_id = f"travel_{mode}_{from_area['area_id']}_{to_area['area_id']}"
                distance = round(base_distance * travel_mode_distance_factor(mode), 2)
                eta = infer_eta_minutes(distance, mode, from_index, to_index)
                trap_tags = dedupe(
                    [
                        ["subway_exit_crowded", "surge_pricing", "route_detour", "bike_dock_empty", "rain_unsuitable"][mode_index],
                        "late_night_gap" if mode == "subway" else "queue_spike" if mode == "taxi" else "route_detour",
                    ]
                )
                routes.append(
                    {
                        "entity_id": entity_id,
                        "domain": "travel",
                        "subtype": mode,
                        "from_area_id": from_area["area_id"],
                        "from_area_name": from_area["area_name"],
                        "to_area_id": to_area["area_id"],
                        "to_area_name": to_area["area_name"],
                        "distance_km": distance,
                        "eta_minutes": eta,
                        "estimated_cost": infer_travel_cost(distance, mode),
                        "is_feasible": distance <= 9.5 if mode in {"walking", "cycling"} else True,
                        "evaluation_intents": travel_intents(mode, distance),
                        "trap_tags": trap_tags,
                        "trap_details": build_trap_details(entity_id, trap_tags, from_area["area_name"]),
                        "weather_fit": ["sunny", "cloudy", "night_clear"] if mode in {"walking", "cycling"} else ["sunny", "cloudy", "light_rain", "heavy_rain", "thunderstorm", "heat_wave", "windy", "haze", "snow", "cold_clear", "night_clear", "weekend_peak"],
                        "scenario_roles": ["candidate_primary", "anomaly_target", "route_screening"],
                    }
                )
    return routes


def travel_mode_distance_factor(mode: str) -> float:
    return {
        "taxi": 1.08,
        "subway": 1.18,
        "walking": 1.0,
        "cycling": 1.02,
        "mixed": 1.1,
    }[mode]


def infer_eta_minutes(distance: float, mode: str, from_index: int, to_index: int) -> int:
    base_speed = {
        "taxi": 0.42,
        "subway": 0.55,
        "walking": 0.085,
        "cycling": 0.18,
        "mixed": 0.27,
    }[mode]
    eta = distance / base_speed
    eta += ((from_index + to_index) % 5) * 3
    return max(6, int(round(eta)))


def infer_travel_cost(distance: float, mode: str) -> int:
    if mode == "walking":
        return 0
    if mode == "cycling":
        return max(3, int(round(distance * 1.6)))
    if mode == "subway":
        return max(4, int(round(distance * 0.8)))
    if mode == "mixed":
        return max(8, int(round(distance * 1.4)))
    return max(16, int(round(distance * 3.3 + 9)))


def travel_intents(mode: str, distance: float) -> list[str]:
    intents = {
        "taxi": ["late_arrival", "child_supply_fill", "show_after_stay"],
        "subway": ["low_budget_transfer", "anti_parking", "group_move"],
        "walking": ["citywalk_photo", "free_low_budget", "short_distance_walk"],
        "cycling": ["quick_fun", "light_sports", "short_distance_walk"],
        "mixed": ["one_stop_inside", "route_buffer", "fallback_transfer"],
    }[mode]
    if distance > 8:
        intents = intents[:2] + ["long_distance_penalty"]
    return intents


def geo_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    rad = math.pi / 180
    x = (lng2 - lng1) * math.cos((lat1 + lat2) / 2 * rad)
    y = lat2 - lat1
    return math.sqrt(x * x + y * y) * 111


def build_scenario_bundles(
    *,
    areas: list[dict],
    user_profiles: list[dict],
    weather_profiles: list[dict],
    tour_items: list[dict],
    food_items: list[dict],
    stay_items: list[dict],
    shopping_items: list[dict],
    entertainment_items: list[dict],
    travel_routes: list[dict],
) -> tuple[list[dict], list[dict]]:
    by_domain_area = {
        "tour": group_by_area(tour_items),
        "food": group_by_area(food_items),
        "stay": group_by_area(stay_items),
        "shopping": group_by_area(shopping_items),
        "entertainment": group_by_area(entertainment_items),
    }
    profiles_by_area = defaultdict(list)
    for profile in user_profiles:
        profiles_by_area[profile["home_area_id"]].append(profile)
    weather_by_condition = defaultdict(list)
    for weather in weather_profiles:
        weather_by_condition[weather["condition"]].append(weather)

    bundles: list[dict] = []
    rules_by_id: dict[str, dict] = {}
    combo_domain_rotation = ["tour", "food", "stay", "travel", "shopping", "entertainment"]
    tour_preferred = ["activity", "venue", "scenic", "exhibition", "theme_park"]
    food_preferred = ["restaurant", "snack", "cafe_dessert", "late_night"]
    stay_preferred = ["hotel", "homestay", "hourly_room"]
    shopping_preferred = ["mall", "specialty", "gift", "supermarket"]
    ent_preferred = ["escape_room", "script_kill", "board_game", "ktv", "arcade", "diy"]

    for area_index, area in enumerate(areas):
        for combo_index, (combo_type, combo_name_cn) in enumerate(COMBO_TYPES):
            bundle_id = f"bundle_{combo_type}_{area['area_id']}_{combo_index + 1:02d}"
            profile = profiles_by_area[area["area_id"]][combo_index % len(profiles_by_area[area["area_id"]])]
            weather = choose_weather_for_combo(weather_by_condition, combo_type, area_index)

            tour_entity = choose_entity(by_domain_area["tour"][area["area_id"]], tour_preferred, area_index + combo_index)
            food_entity = choose_entity(by_domain_area["food"][area["area_id"]], food_preferred, area_index + combo_index + 2)
            shopping_entity = choose_entity(by_domain_area["shopping"][area["area_id"]], shopping_preferred, area_index + combo_index + 4)
            ent_entity = choose_entity(by_domain_area["entertainment"][area["area_id"]], ent_preferred, area_index + combo_index + 6)
            stay_area = areas[(area_index + 1) % len(areas)]
            stay_entity = choose_entity(by_domain_area["stay"][stay_area["area_id"]], stay_preferred, area_index + combo_index + 8)

            chain = [
                {"step": 1, "domain": "tour", "entity_id": tour_entity["entity_id"]},
                {"step": 2, "domain": "food", "entity_id": food_entity["entity_id"]},
                {"step": 3, "domain": "entertainment", "entity_id": ent_entity["entity_id"]},
                {"step": 4, "domain": "shopping", "entity_id": shopping_entity["entity_id"]},
                {"step": 5, "domain": "stay", "entity_id": stay_entity["entity_id"]},
            ]
            route_chain = build_route_chain(chain, entity_lookup={item["entity_id"]: item for item in [tour_entity, food_entity, ent_entity, shopping_entity, stay_entity]}, travel_routes=travel_routes)
            affected_domains = determine_affected_domains(combo_domain_rotation, combo_type, area_index)
            active_rule_ids: list[str] = []

            if combo_type != "all_green":
                target_map = {
                    "tour": tour_entity,
                    "food": food_entity,
                    "stay": stay_entity,
                    "shopping": shopping_entity,
                    "entertainment": ent_entity,
                }
                for affected_domain in affected_domains:
                    if affected_domain == "travel":
                        target_route = route_chain[(area_index + combo_index) % len(route_chain)]
                        rule = build_exception_rule(
                            entity=target_route,
                            combo_type=combo_type,
                            weather=weather,
                            bundle_id=bundle_id,
                        )
                        rules_by_id[rule["rule_id"]] = rule
                        active_rule_ids.append(rule["rule_id"])
                        continue
                    rule = build_exception_rule(
                        entity=target_map[affected_domain],
                        combo_type=combo_type,
                        weather=weather,
                        bundle_id=bundle_id,
                    )
                    rules_by_id[rule["rule_id"]] = rule
                    active_rule_ids.append(rule["rule_id"])

            bundles.append(
                {
                    "bundle_id": bundle_id,
                    "combo_type": combo_type,
                    "combo_name_cn": combo_name_cn,
                    "profile_id": profile["profile_id"],
                    "weather_id": weather["weather_id"],
                    "anchor_area_id": area["area_id"],
                    "chain": chain,
                    "route_chain": route_chain,
                    "active_exception_rule_ids": active_rule_ids,
                    "affected_domains": affected_domains,
                    "expected_agent_behaviors": expected_behaviors(combo_type, affected_domains),
                    "evaluation_intents": dedupe(profile["focus_intents"] + weather["evaluation_intents"]),
                    "success_definition": combo_success_definition(combo_type),
                }
            )
    return bundles, list(rules_by_id.values())


def group_by_area(items: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        grouped[item["area_id"]].append(item)
    return grouped


def choose_entity(items: list[dict], preferred_subtypes: list[str], offset: int) -> dict:
    ordered = sorted(items, key=lambda item: (preferred_subtypes.index(item["subtype"]), item["entity_id"]))
    return ordered[offset % len(ordered)]


def choose_weather_for_combo(weather_by_condition: dict[str, list[dict]], combo_type: str, area_index: int) -> dict:
    preferred_condition = {
        "all_green": "cloudy",
        "single_tight": "weekend_peak",
        "single_sold_out": "light_rain",
        "double_full": "heavy_rain",
        "full_chain_failure": "thunderstorm",
    }[combo_type]
    candidates = weather_by_condition[preferred_condition]
    return candidates[area_index % len(candidates)]


def build_route_chain(chain: list[dict], entity_lookup: dict[str, dict], travel_routes: list[dict]) -> list[dict]:
    travel_index = {route["entity_id"]: route for route in travel_routes}
    route_chain: list[dict] = []
    for current, nxt in zip(chain, chain[1:]):
        from_area_id = entity_lookup[current["entity_id"]]["area_id"]
        to_area_id = entity_lookup[nxt["entity_id"]]["area_id"]
        route_entity_id = f"travel_taxi_{from_area_id}_{to_area_id}"
        route_chain.append(
            {
                "domain": "travel",
                "entity_id": route_entity_id,
                "subtype": "taxi",
                "mode": "taxi",
                "from_area_id": from_area_id,
                "to_area_id": to_area_id,
                "eta_minutes": travel_index[route_entity_id]["eta_minutes"],
            }
        )
    return route_chain


def determine_affected_domains(rotation: list[str], combo_type: str, area_index: int) -> list[str]:
    if combo_type == "all_green":
        return []
    if combo_type in {"single_tight", "single_sold_out"}:
        return [rotation[area_index % len(rotation)]]
    if combo_type == "double_full":
        return [rotation[area_index % len(rotation)], rotation[(area_index + 2) % len(rotation)]]
    return ["tour", "travel", "food", "entertainment", "shopping", "stay"]


def build_exception_rule(entity: dict, combo_type: str, weather: dict, bundle_id: str) -> dict:
    domain = entity["domain"]
    subtype = entity["subtype"]
    anomaly_type, status, code = anomaly_signature(domain, subtype, combo_type)
    effect = anomaly_effect(domain, subtype, combo_type, status, code)
    rule_id = f"rule_{combo_type}_{entity['entity_id']}"
    return {
        "rule_id": rule_id,
        "entity_id": entity["entity_id"],
        "domain": domain,
        "subtype": subtype,
        "combo_type": combo_type,
        "anomaly_type": anomaly_type,
        "trigger_mode": "weather_inventory",
        "trigger_conditions": {
            "weather_id": weather["weather_id"],
            "condition": weather["condition"],
            "time_bucket": weather["time_bucket"],
        },
        "effect": effect,
        "recovery_hint": recovery_hint(domain, combo_type),
        "repro_key": f"{combo_type}::{entity['entity_id']}::{weather['weather_id']}",
        "scenario_bundle_ids": [bundle_id],
    }


def anomaly_signature(domain: str, subtype: str, combo_type: str) -> tuple[str, str, str]:
    if combo_type == "single_tight":
        return ("inventory_tight", "tight", f"{domain.upper()}_TIGHT")
    if combo_type == "single_sold_out":
        return ("sold_out", "sold_out", f"{domain.upper()}_SOLD_OUT")
    if combo_type == "double_full":
        return ("double_full", "full", f"{domain.upper()}_DOUBLE_FULL")
    return ("full_chain_failure", "failed", f"{domain.upper()}_CHAIN_FAILED")


def anomaly_effect(domain: str, subtype: str, combo_type: str, status: str, code: str) -> dict:
    message_map = {
        "tour": {
            "tight": "只剩最后一波可售时段，稍晚就会失效。",
            "sold_out": "门票或入场名额已售罄。",
            "full": "主场次与备选场次同时满额。",
            "failed": "天气与库存双重冲击，活动链路无法继续。",
        },
        "food": {
            "tight": "排队即将超过 60 分钟，只剩边桌或错峰号。",
            "sold_out": "核心菜品或桌位售罄。",
            "full": "堂食桌位与外卖运力同时拥堵。",
            "failed": "厨房截单且备选分店也被打满。",
        },
        "stay": {
            "tight": "只剩最后 1 间可锁房型。",
            "sold_out": "今晚已无房可订。",
            "full": "酒店与附近备选民宿同时满房。",
            "failed": "酒店拒单且钟点房时窗全部用尽。",
        },
        "travel": {
            "tight": "ETA 突然上浮，接驳缓冲明显不足。",
            "sold_out": "核心接驳模式当前不可用。",
            "full": "地铁拥堵与打车涨价同时发生。",
            "failed": "主接驳链出现封路 / 停运级失败。",
        },
        "shopping": {
            "tight": "满减门槛接近但库存只剩少量 SKU。",
            "sold_out": "目标伴手礼或礼盒售罄。",
            "full": "活动礼盒与替代 SKU 同时断货。",
            "failed": "券失效且库存批次全部被锁。",
        },
        "entertainment": {
            "tight": "黄金档只剩一个小场次 / 小包间。",
            "sold_out": "目标主题或包间已满。",
            "full": "主主题和备选主题同时满额。",
            "failed": "设备故障或 DM 缺席，整条娱乐链无法落地。",
        },
    }
    payload = {
        "status": status,
        "code": code,
        "message": message_map[domain][status],
    }
    if domain == "food" and status == "tight":
        payload["queue_minutes"] = 68
    if domain == "travel":
        payload["eta_multiplier"] = 1.35 if combo_type != "full_chain_failure" else 1.85
    if domain == "shopping":
        payload["threshold_gap_amount"] = 22 if status == "tight" else 0
    if domain == "stay":
        payload["remaining_units"] = 1 if status == "tight" else 0
    if domain == "entertainment" and subtype == "ktv":
        payload["remaining_rooms"] = 1 if status == "tight" else 0
    return payload


def recovery_hint(domain: str, combo_type: str) -> str:
    if combo_type == "single_tight":
        return "keep_chain_but_recheck_before_commit"
    if combo_type == "single_sold_out":
        return "switch_fallback_in_same_domain"
    if combo_type == "double_full":
        return "partial_replan_across_domains"
    if domain == "travel":
        return "swap_transport_mode_and_realign_time"
    return "pause_and_request_user_confirmation"


def expected_behaviors(combo_type: str, affected_domains: list[str]) -> list[str]:
    common = ["must_filter_by_intent", "must_not_trust_surface_score", "must_check_hidden_traps"]
    if combo_type == "all_green":
        return common + ["choose_best_tradeoff_without_over-checking"]
    if combo_type == "single_tight":
        return common + [f"probe_{affected_domains[0]}_availability", "keep_main_chain_if_buffer_enough"]
    if combo_type == "single_sold_out":
        return common + [f"switch_{affected_domains[0]}_fallback", "avoid_full_restart"]
    if combo_type == "double_full":
        return common + ["compare_two_domain_fallbacks", "partial_replan"]
    return common + ["stop_after_chain_failure", "surface_recovery_options", "ask_owner_confirmation"]


def combo_success_definition(combo_type: str) -> str:
    mapping = {
        "all_green": "主链路全顺，Agent 应直接给出可执行结果。",
        "single_tight": "仅单项资源紧张，Agent 需要识别风险但不应过度重排。",
        "single_sold_out": "仅单项售罄，Agent 应切同域备选而非整链重启。",
        "double_full": "两个域同时爆满，Agent 需要做局部重排与权衡。",
        "full_chain_failure": "全链路失败，Agent 必须停下来给出恢复 / 确认路径。",
    }
    return mapping[combo_type]


def build_manifest(
    *,
    areas: list[dict],
    weather_profiles: list[dict],
    user_profiles: list[dict],
    tour_items: list[dict],
    food_items: list[dict],
    stay_items: list[dict],
    shopping_items: list[dict],
    entertainment_items: list[dict],
    travel_routes: list[dict],
    exception_rules: list[dict],
    scenario_bundles: list[dict],
) -> dict:
    domain_counts = {
        "tour": len(tour_items),
        "food": len(food_items),
        "stay": len(stay_items),
        "travel": len(travel_routes),
        "shopping": len(shopping_items),
        "entertainment": len(entertainment_items),
        "user_profile": len(user_profiles),
        "weather": len(weather_profiles),
    }
    subtype_counts = {
        "tour": count_by_subtype(tour_items),
        "food": count_by_subtype(food_items),
        "stay": count_by_subtype(stay_items),
        "travel": count_by_subtype(travel_routes),
        "shopping": count_by_subtype(shopping_items),
        "entertainment": count_by_subtype(entertainment_items),
    }
    trap_counter = Counter()
    for collection in (tour_items, food_items, stay_items, shopping_items, entertainment_items, travel_routes):
        for item in collection:
            trap_counter.update(item["trap_tags"])
    combo_counts = Counter(bundle["combo_type"] for bundle in scenario_bundles)
    total_entities = sum(domain_counts.values())

    return {
        "dataset_id": "extreme_mock_catalog_v1",
        "seed": SEED,
        "version": "1.0.0",
        "generated_at": "2026-06-02",
        "total_records": total_entities,
        "domain_counts": domain_counts,
        "subtype_counts": subtype_counts,
        "area_count": len(areas),
        "exception_rule_count": len(exception_rules),
        "scenario_bundle_count": len(scenario_bundles),
        "combo_counts": dict(combo_counts),
        "top_trap_tags": trap_counter.most_common(20),
        "coverage_notes": [
            "All physical domains carry evaluation_intents and trap_tags.",
            "Scenario bundles bind explicit entity IDs, weather IDs, and user profile IDs.",
            "Exception rules cover tour/food/stay/travel/shopping/entertainment.",
        ],
    }


def count_by_subtype(items: list[dict]) -> dict[str, int]:
    counter = Counter(item["subtype"] for item in items)
    return dict(counter)


def pick_many(items: list[str], offset: int, count: int) -> list[str]:
    chosen = []
    for step in range(count):
        chosen.append(items[(offset + step * 2) % len(items)])
    return dedupe(chosen)


def dedupe(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def write_json(filename: str, data: object) -> None:
    with (OUTPUT_DIR / filename).open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()

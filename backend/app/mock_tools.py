from __future__ import annotations

from app.mock_catalog import extreme_mock_catalog
from app.schemas import ScriptStepResult, TaskState


SCENARIO_TO_COMBO_TYPE = {
    "normal": "all_green",
    "sold_out": "single_sold_out",
    "timeout": "single_tight",
    "hold_fail": "double_full",
    "double_full": "double_full",
    "full_chain_failure": "full_chain_failure",
}

COMBO_SEQUENCE = {
    "all_green": ["pre_check", "hold", "commit"],
    "single_sold_out": ["pre_check"],
    "single_tight": ["pre_check", "hold", "renew", "commit", "probe_status", "probe_status"],
    "double_full": ["pre_check", "hold"],
    "full_chain_failure": ["pre_check", "hold", "commit", "compensate"],
}

GENERIC_RULE_FAILURE_CODE = {
    "single_sold_out": "SOLD_OUT",
    "single_tight": "COMMIT_TIMEOUT",
    "double_full": "HOLD_FAILED",
    "full_chain_failure": "COMMIT_FAILED_DEFINITE",
}


class MockToolCatalog:
    def extract_scenario_id(self, text: str) -> str | None:
        lowered = text.lower()
        if "full_chain_failure" in lowered or "全链路失败" in text:
            return "full_chain_failure"
        if "double_full" in lowered or "双满" in text:
            return "double_full"
        if "sold_out" in lowered or "售罄" in text:
            return "sold_out"
        if "timeout" in lowered or "超时" in text:
            return "timeout"
        if "hold_fail" in lowered or "锁定失败" in text:
            return "hold_fail"
        return None

    def extract_chaos_mode(self, text: str) -> bool | None:
        lowered = text.lower()
        if "chaos_off" in lowered or "关闭混沌" in text:
            return False
        if "chaos" in lowered or "混沌" in text:
            return True
        return None

    def extract_chaos_profile(self, text: str) -> str | None:
        lowered = text.lower()
        if "chaos_compensate" in lowered or "混沌补偿" in text:
            return "compensate"
        if "chaos" in lowered or "混沌" in text:
            return "timeout"
        return None

    def resolve_scenario_id(self, text: str) -> str:
        return self.extract_scenario_id(text) or "normal"

    def consume_script_step(self, task_state: TaskState, operation: str) -> ScriptStepResult:
        combo_type = self._resolve_combo_type(task_state)
        expected_sequence = COMBO_SEQUENCE[combo_type]
        current_index = task_state.scenario_step

        if current_index >= len(expected_sequence):
            return self._apply_chaos_mode(
                self._default_step_result(task_state, operation),
                task_state,
                operation,
            )

        expected_operation = expected_sequence[current_index]
        if expected_operation != operation:
            if operation in {"renew", "probe_status", "compensate"}:
                return self._apply_chaos_mode(
                    self._default_step_result(task_state, operation),
                    task_state,
                    operation,
                )
            return ScriptStepResult(
                op=operation,
                status="error",
                code="SCRIPT_MISMATCH",
                message=f"mock 脚本当前步骤应为 {expected_operation}，但执行链请求了 {operation}。",
            )

        task_state.scenario_step += 1
        step = self._script_step_for_combo(
            task_state=task_state,
            combo_type=combo_type,
            operation=operation,
            sequence_index=current_index,
        )
        return self._apply_chaos_mode(step, task_state, operation)

    def _script_step_for_combo(
        self,
        *,
        task_state: TaskState,
        combo_type: str,
        operation: str,
        sequence_index: int,
    ) -> ScriptStepResult:
        primary_rule = self._pick_primary_rule(task_state)
        entity = self._entity_for_rule(primary_rule)
        entity_label = self._entity_label(entity)
        domain_label = entity["domain"] if entity is not None else "bundle"
        token_suffix = entity["entity_id"].split("_")[-1] if entity is not None else "default"
        failure_code = GENERIC_RULE_FAILURE_CODE.get(combo_type)

        if combo_type == "all_green":
            return self._default_step_result(task_state, operation)

        if combo_type == "single_sold_out":
            return ScriptStepResult(
                op="pre_check",
                status="failed",
                code=failure_code,
                message=self._rule_message(
                    primary_rule,
                    fallback=f"{entity_label} 在 {domain_label} 域已售罄，当前主方案不能继续执行。",
                ),
                recovery_hint="switch_fallback",
            )

        if combo_type == "single_tight":
            if operation == "pre_check":
                return ScriptStepResult(
                    op="pre_check",
                    status="ok",
                    message=self._rule_message(
                        primary_rule,
                        fallback=f"{entity_label} 仍可执行，但库存和时间窗口都比较紧张。",
                    ),
                )
            if operation == "hold":
                return ScriptStepResult(
                    op="hold",
                    status="ok",
                    message=self._rule_message(
                        primary_rule,
                        fallback=f"{entity_label} 已临时锁定，但 hold 剩余时间很短。",
                    ),
                    reservation_token=f"hold_tight_{token_suffix}",
                    expires_in_seconds=6,
                )
            if operation == "renew":
                return ScriptStepResult(
                    op="renew",
                    status="ok",
                    message=f"{entity_label} 已完成一次短续期，继续为用户争取确认时间。",
                    expires_in_seconds=90,
                )
            if operation == "commit":
                return ScriptStepResult(
                    op="commit",
                    status="uncertain",
                    code=failure_code,
                    message=f"{entity_label} 提交超时，状态暂时不确定，需要 probe。",
                )
            return ScriptStepResult(
                op="probe_status",
                status="uncertain",
                code="PROBE_TIMEOUT",
                message=(
                    f"{entity_label} 第 {sequence_index - 3} 次状态探测仍不确定。"
                    if sequence_index >= 4
                    else f"{entity_label} 状态探测仍不确定。"
                ),
                recovery_hint="task_pause" if sequence_index >= 5 else "retry",
            )

        if combo_type == "double_full":
            if operation == "pre_check":
                return ScriptStepResult(
                    op="pre_check",
                    status="ok",
                    message=self._rule_message(
                        primary_rule,
                        fallback=f"{entity_label} 预检通过，但多个关键节点都接近爆满。",
                    ),
                )
            return ScriptStepResult(
                op="hold",
                status="failed",
                code=failure_code,
                message=self._rule_message(
                    primary_rule,
                    fallback=f"{entity_label} 锁定失败，主资源与备选资源同时拥堵。",
                ),
                recovery_hint="switch_fallback",
            )

        if operation == "pre_check":
            return ScriptStepResult(
                op="pre_check",
                status="ok",
                message=self._rule_message(
                    primary_rule,
                    fallback=f"{entity_label} 预检勉强通过，但全链路风险很高。",
                ),
            )
        if operation == "hold":
            return ScriptStepResult(
                op="hold",
                status="ok",
                message=f"{entity_label} 临时锁定成功，但后续链路很脆弱。",
                reservation_token=f"hold_chain_{token_suffix}",
                expires_in_seconds=75,
            )
        if operation == "commit":
            return ScriptStepResult(
                op="commit",
                status="failed",
                code=failure_code,
                message=self._rule_message(
                    primary_rule,
                    fallback=f"{entity_label} 提交阶段明确失败，系统需要进入补偿回滚。",
                ),
            )
        return ScriptStepResult(
            op="compensate",
            status="ok",
            message=f"{entity_label} 的补偿动作已经完成，避免任务停在半成功状态。",
        )

    def _default_step_result(self, task_state: TaskState, operation: str) -> ScriptStepResult:
        entity_label = self._default_entity_label(task_state)
        default_map = {
            "pre_check": ScriptStepResult(
                op="pre_check",
                status="ok",
                message=f"{entity_label} 默认资源检查通过。",
            ),
            "hold": ScriptStepResult(
                op="hold",
                status="ok",
                message=f"{entity_label} 默认锁定成功。",
                reservation_token="hold_default_001",
                expires_in_seconds=180,
            ),
            "renew": ScriptStepResult(
                op="renew",
                status="ok",
                message=f"{entity_label} 默认短续期成功。",
                expires_in_seconds=120,
            ),
            "commit": ScriptStepResult(
                op="commit",
                status="ok",
                message=f"{entity_label} 默认提交成功。",
                order_id="order_default_001",
            ),
            "probe_status": ScriptStepResult(
                op="probe_status",
                status="uncertain",
                message=f"{entity_label} 默认状态探测仍不确定。",
                code="PROBE_TIMEOUT",
            ),
            "compensate": ScriptStepResult(
                op="compensate",
                status="ok",
                message=f"{entity_label} 默认补偿完成。",
            ),
        }
        return default_map[operation]

    def _resolve_combo_type(self, task_state: TaskState) -> str:
        if task_state.main_plan and task_state.main_plan.combo_type:
            return task_state.main_plan.combo_type
        return SCENARIO_TO_COMBO_TYPE.get(task_state.scenario_id, "all_green")

    def _pick_primary_rule(self, task_state: TaskState) -> dict | None:
        if task_state.main_plan is None or not task_state.main_plan.active_exception_rule_ids:
            return None

        priority_map: dict[str, int] = {}
        for index, stop in enumerate(task_state.main_plan.stops):
            if stop.entity_id:
                priority_map[stop.entity_id] = index

        bundle = None
        if task_state.main_plan.source_bundle_id:
            bundle = extreme_mock_catalog.get_scenario_bundle(task_state.main_plan.source_bundle_id)

        rules: list[dict] = []
        for rule_id in task_state.main_plan.active_exception_rule_ids:
            if bundle and rule_id not in bundle["active_exception_rule_ids"]:
                continue
            rule = next(
                (item for item in extreme_mock_catalog.exception_rules if item["rule_id"] == rule_id),
                None,
            )
            if rule is not None:
                rules.append(rule)

        if not rules:
            return None

        rules.sort(
            key=lambda rule: (
                priority_map.get(rule["entity_id"], 100 if rule["domain"] != "travel" else 200),
                rule["rule_id"],
            )
        )
        return rules[0]

    def _entity_for_rule(self, rule: dict | None) -> dict | None:
        if rule is None:
            return None
        entity = extreme_mock_catalog.get_entity(rule["entity_id"])
        if entity is not None:
            return entity
        return next(
            (route for route in extreme_mock_catalog.travel if route["entity_id"] == rule["entity_id"]),
            None,
        )

    def _default_entity_label(self, task_state: TaskState) -> str:
        if task_state.main_plan and task_state.main_plan.stops:
            return task_state.main_plan.stops[0].name
        return "当前主链路资源"

    def _entity_label(self, entity: dict | None) -> str:
        if entity is None:
            return "当前主链路资源"
        if "name" in entity:
            return str(entity["name"])
        if entity.get("domain") == "travel":
            return f"{entity.get('from_area_name', '起点')} -> {entity.get('to_area_name', '终点')}"
        return str(entity.get("entity_id", "当前主链路资源"))

    def _rule_message(self, rule: dict | None, fallback: str) -> str:
        if rule is None:
            return fallback
        message = (rule.get("effect") or {}).get("message")
        if not message:
            return fallback
        return f"{message} [rule={rule['rule_id']}]"

    def _apply_chaos_mode(
        self,
        step: ScriptStepResult,
        task_state: TaskState,
        operation: str,
    ) -> ScriptStepResult:
        if not task_state.chaos_mode:
            return step

        profile = task_state.chaos_profile or "timeout"

        if profile == "timeout" and operation == "commit" and step.status == "ok":
            return step.model_copy(
                update={
                    "status": "uncertain",
                    "code": "COMMIT_TIMEOUT",
                    "order_id": None,
                    "message": f"{step.message} [chaos mode: 提交状态被扰动为不确定]",
                }
            )

        if profile == "compensate" and operation == "commit" and step.status == "ok":
            return step.model_copy(
                update={
                    "status": "failed",
                    "code": "COMMIT_FAILED_DEFINITE",
                    "order_id": None,
                    "message": f"{step.message} [chaos mode: 提交被打成明确失败]",
                }
            )

        return step


mock_tools = MockToolCatalog()

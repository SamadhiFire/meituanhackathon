from __future__ import annotations

from app import executor
from app.schemas import (
    ExecutionState,
    NextUIAction,
    RecoveryAction,
    RecoveryDecisionPayload,
    TaskState,
)


def retry(message: str) -> RecoveryDecisionPayload:
    return RecoveryDecisionPayload(
        action=RecoveryAction.RETRY,
        message=message,
        next_ui_action=NextUIAction.RESUME_TASK,
    )


def switch_fallback(task_state: TaskState, failure_code: str) -> RecoveryDecisionPayload:
    if task_state.fallback_plan is None:
        return partial_replan("当前没有可切换的备选方案，转为局部重规划。", failure_code)

    return RecoveryDecisionPayload(
        action=RecoveryAction.SWITCH_FALLBACK,
        message="主方案当前不可执行，系统已经切到备选恢复路径，请你决定是否接受备选方案。",
        next_ui_action=NextUIAction.CHOOSE_FALLBACK,
        failure_code=failure_code,
    )


def downgrade(message: str, failure_code: str | None = None) -> RecoveryDecisionPayload:
    return RecoveryDecisionPayload(
        action=RecoveryAction.DOWNGRADE,
        message=message,
        next_ui_action=NextUIAction.MANUAL_CONFIRM,
        failure_code=failure_code,
    )


def partial_replan(message: str, failure_code: str | None = None) -> RecoveryDecisionPayload:
    return RecoveryDecisionPayload(
        action=RecoveryAction.PARTIAL_REPLAN,
        message=message,
        next_ui_action=NextUIAction.PARTIAL_CONFIRM,
        failure_code=failure_code,
    )


def ask_confirm(message: str, failure_code: str | None = None) -> RecoveryDecisionPayload:
    return RecoveryDecisionPayload(
        action=RecoveryAction.ASK_CONFIRM,
        message=message,
        next_ui_action=NextUIAction.MANUAL_CONFIRM,
        failure_code=failure_code,
    )


def compensate(task_state: TaskState, execution_state: ExecutionState) -> RecoveryDecisionPayload:
    failure_code = execution_state.result.failure_code if execution_state.result else None
    executor.compensate(task_state, execution_state)
    return RecoveryDecisionPayload(
        action=RecoveryAction.COMPENSATE,
        message="已经触发补偿处理，避免系统停在半完成状态。",
        next_ui_action=NextUIAction.MANUAL_CONFIRM,
        failure_code=failure_code,
    )


def task_pause(
    execution_state: ExecutionState,
    reason: str,
    failure_code: str | None = None,
) -> RecoveryDecisionPayload:
    execution_state.execution_status = "task_paused"
    execution_state.pause_reason = reason
    return RecoveryDecisionPayload(
        action=RecoveryAction.TASK_PAUSE,
        message=reason,
        next_ui_action=NextUIAction.TASK_PAUSED,
        pause_reason=reason,
        failure_code=failure_code,
    )


def handle_execution_failure(
    task_state: TaskState,
    execution_state: ExecutionState,
    failure_code: str | None,
) -> RecoveryDecisionPayload:
    if failure_code == "SOLD_OUT":
        return switch_fallback(task_state, failure_code)

    if failure_code == "HOLD_FAILED":
        return switch_fallback(task_state, failure_code)

    if failure_code == "RENEW_LIMIT_REACHED":
        return switch_fallback(task_state, failure_code)

    if failure_code == "PLAN_EXPIRED_NOT_COMMITTED":
        return ask_confirm(
            "之前的 hold 已经过期，旧的 reservation token 不能再提交了。请重新确认是否继续这版方案，或者改走备选/局部重排。",
            failure_code,
        )

    if failure_code == "REPLAN_LIMIT_REACHED":
        return task_pause(
            execution_state,
            reason="同一个任务已经连续重规划过多次，系统先暂停下来，等你决定是继续当前任务还是改成新任务。",
            failure_code=failure_code,
        )

    if failure_code == "COMMIT_TIMEOUT":
        return ask_confirm(
            "提交状态暂时不确定，我会先查状态；如果连续两次仍不确定，就把任务挂起等你决策。",
            failure_code,
        )

    if failure_code == "PROBE_TIMEOUT":
        if execution_state.uncertain_count >= 2:
            return task_pause(
                execution_state,
                reason="连续两次状态探测仍不确定，系统先停下来等待你的下一步决定。",
                failure_code=failure_code,
            )
        return retry("状态仍不确定，准备再查一次。")

    if failure_code == "SCRIPT_MISMATCH":
        return ask_confirm(
            "脚本化场景和当前执行链不一致，我先停下来请你确认下一步。",
            failure_code,
        )

    return downgrade("这条执行链暂时无法自动恢复，我先切回人工确认。", failure_code)

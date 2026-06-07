from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.mock_tools import mock_tools
from app.schemas import ExecutionResult, ExecutionState, ExecutionTimelineItem, TaskState


def start_attempt(execution_state: ExecutionState) -> int:
    execution_state.attempt_count += 1
    return execution_state.attempt_count


def pre_check(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    step = mock_tools.consume_script_step(task_state, "pre_check")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="pre_check",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)

    if step.status == "ok":
        execution_state.execution_status = "pre_checked"
    else:
        execution_state.execution_status = "pre_check_failed"
        execution_state.result = ExecutionResult(failure_code=step.code)

    return item


def hold(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    step = mock_tools.consume_script_step(task_state, "hold")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="hold",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)

    if step.status == "ok":
        expires_at = (
            datetime.now(UTC) + timedelta(seconds=step.expires_in_seconds or 90)
        ).isoformat()
        execution_state.reservation_token = step.reservation_token
        execution_state.expires_at = expires_at
        execution_state.result = ExecutionResult(
            reservation_token=step.reservation_token,
            expires_at=expires_at,
        )
        execution_state.execution_status = "held"
    else:
        execution_state.execution_status = "hold_failed"
        execution_state.result = ExecutionResult(failure_code=step.code)

    return item


def renew(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    if execution_state.renew_count >= 1:
        item = _build_timeline_item(
            execution_state=execution_state,
            step="renew",
            status="failed",
            message="已达到最多一次短续期上限。",
            code="RENEW_LIMIT_REACHED",
        )
        execution_state.timeline.append(item)
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            failure_code="RENEW_LIMIT_REACHED",
        )
        return item

    step = mock_tools.consume_script_step(task_state, "renew")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="renew",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)

    if step.status == "ok":
        expires_at = (
            datetime.now(UTC) + timedelta(seconds=step.expires_in_seconds or 60)
        ).isoformat()
        execution_state.renew_count += 1
        execution_state.expires_at = expires_at
        execution_state.execution_status = "renewed"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=expires_at,
        )
    else:
        execution_state.execution_status = "renew_failed"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            failure_code=step.code,
        )

    return item


def commit(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    step = mock_tools.consume_script_step(task_state, "commit")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="commit",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)

    if step.status == "ok":
        execution_state.execution_status = "committed"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            order_id=step.order_id,
            booking_id=step.booking_id,
            queue_id=step.queue_id,
        )
    elif step.status == "uncertain":
        execution_state.execution_status = "commit_uncertain"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            failure_code=step.code,
        )
    else:
        execution_state.execution_status = "commit_failed"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            failure_code=step.code,
        )

    return item


def probe_status(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    step = mock_tools.consume_script_step(task_state, "probe_status")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="probe_status",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)

    if step.status == "ok":
        previous_order_id = execution_state.result.order_id if execution_state.result else None
        execution_state.execution_status = "committed"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            order_id=step.order_id or previous_order_id,
            booking_id=step.booking_id,
            queue_id=step.queue_id,
        )
    else:
        execution_state.uncertain_count += 1
        execution_state.execution_status = "status_uncertain"
        execution_state.result = ExecutionResult(
            reservation_token=execution_state.reservation_token,
            expires_at=execution_state.expires_at,
            failure_code=step.code,
        )

    return item


def compensate(task_state: TaskState, execution_state: ExecutionState) -> ExecutionTimelineItem:
    previous_failure_code = execution_state.result.failure_code if execution_state.result else None
    step = mock_tools.consume_script_step(task_state, "compensate")
    item = _build_timeline_item(
        execution_state=execution_state,
        step="compensate",
        status=step.status,
        message=step.message,
        code=step.code,
    )
    execution_state.timeline.append(item)
    execution_state.execution_status = "compensated"
    execution_state.reservation_token = None
    execution_state.expires_at = None
    execution_state.result = ExecutionResult(
        failure_code=step.code or previous_failure_code,
        recovery_action="compensate",
    )
    return item


def should_warn_expiring(execution_state: ExecutionState) -> bool:
    if execution_state.expires_at is None:
        return False

    expires_at = datetime.fromisoformat(execution_state.expires_at)
    remaining_seconds = (expires_at - datetime.now(UTC)).total_seconds()
    return remaining_seconds <= 30


def is_hold_expired(execution_state: ExecutionState) -> bool:
    if execution_state.expires_at is None:
        return False

    expires_at = datetime.fromisoformat(execution_state.expires_at)
    return datetime.now(UTC) >= expires_at


def mark_plan_expired_not_committed(execution_state: ExecutionState) -> ExecutionTimelineItem:
    item = _build_timeline_item(
        execution_state=execution_state,
        step="plan_expired_not_committed",
        status="expired",
        message="持有的 reservation token 已过期，旧锁定不能再提交。",
        code="PLAN_EXPIRED_NOT_COMMITTED",
    )
    execution_state.timeline.append(item)
    execution_state.execution_status = "plan_expired_not_committed"
    execution_state.result = ExecutionResult(
        reservation_token=execution_state.reservation_token,
        expires_at=execution_state.expires_at,
        failure_code="PLAN_EXPIRED_NOT_COMMITTED",
    )
    execution_state.reservation_token = None
    execution_state.expires_at = None
    return item


def _build_timeline_item(
    execution_state: ExecutionState,
    step: str,
    status: str,
    message: str,
    code: str | None,
) -> ExecutionTimelineItem:
    return ExecutionTimelineItem(
        step=step,
        status=status,
        message=message,
        timestamp=datetime.now(UTC).isoformat(),
        code=code,
        attempt=max(execution_state.attempt_count, 1),
    )

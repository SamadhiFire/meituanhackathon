from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from app.config import (
    LLM_CHAT_COMPLETIONS_URL,
    LLM_EXPLANATION_ENABLED,
    LLM_EXTRACTION_ENABLED,
    LLM_MODEL,
    LLM_PROVIDER,
    LLM_ROUTE_ENABLED,
    LLM_TIMEOUT_SECONDS,
    resolve_llm_api_key,
)
from app.schemas import (
    Audience,
    BudgetBand,
    ConstraintExtractionResult,
    DurationPreference,
    IndoorPreference,
    PlanExplanation,
    PlanFocus,
    RouteDecision,
    RouteType,
    StartTimePreference,
    TaskConstraints,
    TaskState,
)


@dataclass
class LLMProbeResult:
    enabled: bool
    provider: str
    model: str | None
    endpoint: str | None
    reachable: bool | None
    latency_ms: int | None
    error: str | None = None
    sample: str | None = None


class QwenLLMRuntime:
    def is_enabled(self) -> bool:
        if os.getenv("PYTEST_CURRENT_TEST") and os.getenv("ALLOW_LIVE_LLM_IN_TESTS") != "true":
            return False
        return bool(resolve_llm_api_key())

    def config_snapshot(self) -> dict[str, Any]:
        return {
            "enabled": self.is_enabled(),
            "provider": LLM_PROVIDER,
            "model": LLM_MODEL,
            "endpoint": LLM_CHAT_COMPLETIONS_URL,
            "route_enabled": LLM_ROUTE_ENABLED,
            "extraction_enabled": LLM_EXTRACTION_ENABLED,
            "explanation_enabled": LLM_EXPLANATION_ENABLED,
        }

    def probe(self) -> LLMProbeResult:
        if not self.is_enabled():
            return LLMProbeResult(
                enabled=False,
                provider=LLM_PROVIDER,
                model=LLM_MODEL,
                endpoint=LLM_CHAT_COMPLETIONS_URL,
                reachable=None,
                latency_ms=None,
                error="missing_api_key",
            )

        started_at = time.perf_counter()
        try:
            content = self._chat(
                messages=[
                    {
                        "role": "system",
                        "content": "You are a health probe for a local-life planning agent. Reply with OK only.",
                    },
                    {"role": "user", "content": "ping"},
                ],
                temperature=0.0,
                max_tokens=8,
            )
            latency_ms = int((time.perf_counter() - started_at) * 1000)
            return LLMProbeResult(
                enabled=True,
                provider=LLM_PROVIDER,
                model=LLM_MODEL,
                endpoint=LLM_CHAT_COMPLETIONS_URL,
                reachable=True,
                latency_ms=latency_ms,
                sample=content[:80],
            )
        except Exception as exc:  # pragma: no cover - exercised in live probe
            latency_ms = int((time.perf_counter() - started_at) * 1000)
            return LLMProbeResult(
                enabled=True,
                provider=LLM_PROVIDER,
                model=LLM_MODEL,
                endpoint=LLM_CHAT_COMPLETIONS_URL,
                reachable=False,
                latency_ms=latency_ms,
                error=str(exc),
            )

    def extract_constraints(
        self,
        text: str,
        pending_question_id: str | None = None,
        current_constraints: TaskConstraints | None = None,
    ) -> ConstraintExtractionResult | None:
        if not (self.is_enabled() and LLM_EXTRACTION_ENABLED):
            return None

        payload = {
            "text": text,
            "pending_question_id": pending_question_id,
            "current_constraints": self._constraints_payload(current_constraints),
            "allowed_values": {
                "audience": [member.value for member in Audience],
                "duration_preference": [member.value for member in DurationPreference],
                "start_time_preference": [member.value for member in StartTimePreference],
                "plan_focus": [member.value for member in PlanFocus],
                "budget_band": [member.value for member in BudgetBand],
                "indoor_preference": [member.value for member in IndoorPreference],
            },
        }
        try:
            response = self._chat_json(
                system_prompt=(
                    "You extract structured preferences for a Chinese local-life planning assistant. "
                    "Only use the allowed enum values. "
                    "Only mark a field as recognized when it is explicitly supported by the user's latest text. "
                    "Do not guess or fill missing trip details from context. "
                    "If a field is not supported by the user's text, return null for that field. "
                    "party_size must be an integer when present. "
                    "Return strict JSON with keys audience, party_size, duration_preference, start_time_preference, plan_focus, budget_band, indoor_preference, recognized_fields."
                ),
                user_payload=payload,
                temperature=0.0,
                max_tokens=240,
            )
        except RuntimeError:
            return None
        if not response:
            return None

        patch = TaskConstraints(
            audience=self._parse_enum(Audience, response.get("audience")),
            party_size=self._parse_party_size(response.get("party_size")),
            duration_preference=self._parse_enum(
                DurationPreference,
                response.get("duration_preference"),
            ),
            start_time_preference=self._parse_enum(
                StartTimePreference,
                response.get("start_time_preference"),
            ),
            plan_focus=self._parse_enum(PlanFocus, response.get("plan_focus")),
            budget_band=self._parse_enum(BudgetBand, response.get("budget_band")),
            indoor_preference=self._parse_enum(
                IndoorPreference,
                response.get("indoor_preference"),
            ),
        )
        allowed_fields = {
            "audience",
            "party_size",
            "duration_preference",
            "start_time_preference",
            "plan_focus",
            "budget_band",
            "indoor_preference",
        }
        raw_recognized_fields = response.get("recognized_fields")
        recognized_fields = (
            [
                field_name
                for field_name in raw_recognized_fields
                if isinstance(field_name, str) and field_name in allowed_fields
            ]
            if isinstance(raw_recognized_fields, list)
            else []
        )
        for field_name in allowed_fields:
            if field_name not in recognized_fields:
                setattr(patch, field_name, None)

        return ConstraintExtractionResult(
            patch=patch,
            recognized_fields=recognized_fields,
        )

    def classify_route(
        self,
        *,
        text: str,
        has_task_context: bool,
        has_main_plan: bool,
        constraints_summary: str,
        plan_summary: str,
    ) -> RouteDecision | None:
        if not (self.is_enabled() and LLM_ROUTE_ENABLED and has_task_context):
            return None

        try:
            response = self._chat_json(
                system_prompt=(
                    "You classify the latest user message for a local-life planning agent. "
                    "Choose only one route_type from: new_task, update_constraints, explain_request, pause_request. "
                    "Prefer update_constraints when the user is refining the current task. "
                    "Prefer new_task only when the user clearly starts a separate request. "
                    "Return strict JSON with keys route_type, confidence, reason."
                ),
                user_payload={
                    "text": text,
                    "has_task_context": has_task_context,
                    "has_main_plan": has_main_plan,
                    "constraints_summary": constraints_summary,
                    "plan_summary": plan_summary,
                },
                temperature=0.0,
                max_tokens=160,
            )
        except RuntimeError:
            return None
        if not response:
            return None

        route_type = self._parse_enum(RouteType, response.get("route_type"))
        if route_type not in {
            RouteType.NEW_TASK,
            RouteType.UPDATE_CONSTRAINTS,
            RouteType.EXPLAIN_REQUEST,
            RouteType.PAUSE_REQUEST,
        }:
            return None

        confidence = response.get("confidence")
        if not isinstance(confidence, (int, float)):
            confidence = 0.7

        return RouteDecision(
            route_type=route_type,
            confidence=max(0.0, min(float(confidence), 0.99)),
            reason=f"llm_router: {response.get('reason') or 'classified ambiguous follow-up'}",
        )

    def build_explanation(self, task_state: TaskState) -> PlanExplanation | None:
        if not (
            self.is_enabled()
            and LLM_EXPLANATION_ENABLED
            and task_state.main_plan is not None
        ):
            return None

        try:
            response = self._chat_json(
                system_prompt=(
                    "You explain plan ranking for a Chinese local-life assistant. "
                    "Return strict JSON with keys main_reasons and fallback_tradeoffs. "
                    "Each value should be an array of 2 to 4 short Chinese bullet phrases."
                ),
                user_payload={
                    "main_plan": {
                        "title": task_state.main_plan.title,
                        "summary": task_state.main_plan.summary,
                        "reasons": task_state.main_plan.reasons,
                        "stops": [stop.model_dump(mode='json') for stop in task_state.main_plan.stops],
                    },
                    "fallback_plan": (
                        {
                            "title": task_state.fallback_plan.title,
                            "summary": task_state.fallback_plan.summary,
                            "reasons": task_state.fallback_plan.reasons,
                            "stops": [
                                stop.model_dump(mode='json') for stop in task_state.fallback_plan.stops
                            ],
                        }
                        if task_state.fallback_plan
                        else None
                    ),
                    "constraints_summary": task_state.constraints_summary,
                },
                temperature=0.2,
                max_tokens=280,
            )
        except RuntimeError:
            return None
        if not response:
            return None

        main_reasons = self._coerce_str_list(response.get("main_reasons"))
        fallback_tradeoffs = self._coerce_str_list(response.get("fallback_tradeoffs"))
        if not main_reasons:
            return None

        return PlanExplanation(
            main_reasons=main_reasons,
            fallback_tradeoffs=fallback_tradeoffs or ["当前暂时没有可比较的备选方案。"],
        )

    def _chat_json(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any] | None:
        content = self._chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(user_payload, ensure_ascii=False),
                },
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start == -1 or end == -1 or end <= start:
                return None
            try:
                return json.loads(content[start : end + 1])
            except json.JSONDecodeError:
                return None

    def _chat(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> str:
        api_key = resolve_llm_api_key()
        if not api_key:
            raise RuntimeError("missing_api_key")

        request_body = json.dumps(
            {
                "model": LLM_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            LLM_CHAT_COMPLETIONS_URL,
            data=request_body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=LLM_TIMEOUT_SECONDS) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:  # pragma: no cover - exercised in live probe
            error_body = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"http_{exc.code}: {error_body}") from exc
        except urllib.error.URLError as exc:  # pragma: no cover - exercised in live probe
            raise RuntimeError(f"network_error: {exc.reason}") from exc
        except OSError as exc:  # pragma: no cover - exercised when local policy blocks sockets
            raise RuntimeError(f"network_error: {exc}") from exc

        parsed = json.loads(body)
        try:
            return parsed["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, AttributeError) as exc:
            raise RuntimeError(f"unexpected_response: {body[:240]}") from exc

    @staticmethod
    def _parse_enum(enum_cls: type, value: Any):
        if not isinstance(value, str):
            return None
        try:
            return enum_cls(value)
        except ValueError:
            return None

    @staticmethod
    def _coerce_str_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()]

    @staticmethod
    def _constraints_payload(constraints: TaskConstraints | None) -> dict[str, str | None]:
        if constraints is None:
            return {
                "audience": None,
                "party_size": None,
                "duration_preference": None,
                "start_time_preference": None,
                "plan_focus": None,
                "budget_band": None,
                "indoor_preference": None,
            }
        return {
            "audience": constraints.audience.value if constraints.audience else None,
            "party_size": str(constraints.party_size) if constraints.party_size is not None else None,
            "duration_preference": (
                constraints.duration_preference.value if constraints.duration_preference else None
            ),
            "start_time_preference": (
                constraints.start_time_preference.value
                if constraints.start_time_preference
                else None
            ),
            "plan_focus": constraints.plan_focus.value if constraints.plan_focus else None,
            "budget_band": constraints.budget_band.value if constraints.budget_band else None,
            "indoor_preference": (
                constraints.indoor_preference.value if constraints.indoor_preference else None
            ),
        }

    @staticmethod
    def _parse_party_size(value: Any) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
        return None


llm_runtime = QwenLLMRuntime()

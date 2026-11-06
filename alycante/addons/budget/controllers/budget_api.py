"""Dashboard and explicit catch-up endpoints for the budget addon."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Sequence

from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.budget.models.common import as_date, as_int_id, round_amount, stored_ids
from alycante.addons.budget.models.generation import (
    ensure_envelope_periods,
    generate_due_payments,
)
from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response
from alycante.i18n import _

SAVINGS_ACCOUNT_TYPES = frozenset({"savings", "investment"})
UPCOMING_LIMIT = 10
ACCOUNT_FIELDS = (
    "id",
    "name",
    "account_type",
    "bank_name",
    "color",
    "balance",
    "savings_goal",
    "savings_progress",
)
ENVELOPE_FIELDS = (
    "id",
    "name",
    "kind",
    "periodicity",
    "amount_planned",
    "color",
    "current_actual",
    "current_remaining",
    "current_percent",
)
UPCOMING_FIELDS = (
    "id",
    "name",
    "kind",
    "amount",
    "account_id",
    "envelope_id",
    "frequency",
    "next_due_date",
    "auto_generate",
)


def _today() -> date:
    return date.today()


def _iso_date(value: Any) -> str | None:
    if value in (None, False, ""):
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        return value[:10]
    return None


def _is_savings(row: dict[str, Any]) -> bool:
    if row.get("account_type") in SAVINGS_ACCOUNT_TYPES:
        return True
    return round_amount(row.get("savings_goal")) > 0


def _parse_until(value: Any) -> date:
    if value in (None, ""):
        return _today()
    try:
        parsed = as_date(value)
    except (ValueError, TypeError, ValidationError) as exc:
        raise ValidationError(_("Invalid until date.")) from exc
    if parsed is None:
        return _today()
    return parsed


def _parse_payment_ids(value: Any) -> Sequence[int] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValidationError(_("payment_ids must be a list."))
    try:
        return stored_ids(value)
    except (ValueError, TypeError) as exc:
        raise ValidationError(_("Invalid payment_ids.")) from exc


def _catch_up(
    env: Any,
    until: date,
    payment_ids: Sequence[int] | None = None,
) -> tuple[int, int]:
    periods = ensure_envelope_periods(env, until)
    created = generate_due_payments(env, until, payment_ids)
    return created, periods


def _serialize_account(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row.get("name"),
        "account_type": row.get("account_type"),
        "bank_name": row.get("bank_name"),
        "color": row.get("color"),
        "balance": round_amount(row.get("balance")),
        "savings_goal": round_amount(row.get("savings_goal")),
        "savings_progress": round_amount(row.get("savings_progress")),
    }


def _serialize_envelope(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row.get("name"),
        "kind": row.get("kind"),
        "periodicity": row.get("periodicity"),
        "amount_planned": round_amount(row.get("amount_planned")),
        "color": row.get("color"),
        "current_actual": round_amount(row.get("current_actual")),
        "current_remaining": round_amount(row.get("current_remaining")),
        "current_percent": round_amount(row.get("current_percent")),
    }


def _serialize_upcoming(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row.get("name"),
        "kind": row.get("kind"),
        "amount": round_amount(row.get("amount")),
        "account_id": as_int_id(row.get("account_id")),
        "envelope_id": as_int_id(row.get("envelope_id")),
        "frequency": row.get("frequency"),
        "next_due_date": _iso_date(row.get("next_due_date")),
        "auto_generate": bool(row.get("auto_generate")),
    }


def _sum_amounts(rows: Sequence[dict[str, Any]], field: str) -> float:
    return round_amount(sum(round_amount(row.get(field)) for row in rows))


def _totals(
    accounts: Sequence[dict[str, Any]],
    savings: Sequence[dict[str, Any]],
    envelopes: Sequence[dict[str, Any]],
) -> dict[str, float]:
    income = [row for row in envelopes if row.get("kind") == "income"]
    expense = [row for row in envelopes if row.get("kind") == "expense"]
    expense_planned = _sum_amounts(expense, "amount_planned")
    expense_actual = _sum_amounts(expense, "current_actual")
    return {
        "balance": _sum_amounts(accounts, "balance"),
        "savings": _sum_amounts(savings, "balance"),
        "savings_goal": _sum_amounts(savings, "savings_goal"),
        "income_planned": _sum_amounts(income, "amount_planned"),
        "income_actual": _sum_amounts(income, "current_actual"),
        "expense_planned": expense_planned,
        "expense_actual": expense_actual,
        "remaining": round_amount(expense_planned - expense_actual),
    }


def _dashboard_payload(env: Any) -> dict[str, Any]:
    account_rows = env["budget.account"].search(
        [("active", "=", True)],
        order="name, id",
    ).read(list(ACCOUNT_FIELDS))
    envelope_rows = env["budget.envelope"].search(
        [("active", "=", True)],
        order="name, id",
    ).read(list(ENVELOPE_FIELDS))
    upcoming_rows = env["budget.recurring.payment"].search(
        [("active", "=", True)],
        order="next_due_date, id",
        limit=UPCOMING_LIMIT,
    ).read(list(UPCOMING_FIELDS))

    accounts = [_serialize_account(row) for row in account_rows]
    savings = [row for row in accounts if _is_savings(row)]
    envelopes = [_serialize_envelope(row) for row in envelope_rows]
    upcoming = [_serialize_upcoming(row) for row in upcoming_rows]
    return {
        "accounts": accounts,
        "savings": savings,
        "envelopes": envelopes,
        "upcoming": upcoming,
        "totals": _totals(accounts, savings, envelopes),
    }


class BudgetMixin:
    def _handle(self, handler):
        try:
            return handler()
        except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
            return orm_error_response(exc)


@route(
    "budget/dashboard/",
    name="budget.api.dashboard",
    module="budget",
    methods=("GET",),
)
class BudgetDashboardView(AuthenticatedAPIView, BudgetMixin):
    def get(self, request: Request) -> Response:
        def handler() -> Response:
            env = get_env()
            _catch_up(env, _today())
            return Response(_dashboard_payload(env))

        return self._handle(handler)


@route(
    "budget/generate/",
    name="budget.api.generate",
    module="budget",
    methods=("POST",),
)
class BudgetGenerateView(AuthenticatedAPIView, BudgetMixin):
    def post(self, request: Request) -> Response:
        def handler() -> Response:
            payload = request.data if isinstance(request.data, dict) else {}
            until = _parse_until(payload.get("until"))
            payment_ids = _parse_payment_ids(payload.get("payment_ids"))
            env = get_env()
            created, periods = _catch_up(env, until, payment_ids)
            return Response({"created": created, "periods": periods})

        return self._handle(handler)

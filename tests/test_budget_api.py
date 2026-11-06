"""Tests for budget dashboard and generate HTTP endpoints."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from typing import Any, Iterator
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.budget.controllers.budget_api import (
    ACCOUNT_FIELDS,
    ENVELOPE_FIELDS,
    UPCOMING_FIELDS,
    BudgetDashboardView,
    BudgetGenerateView,
)
from alycante.http.auth import login_user
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules

TODAY = date(2026, 11, 6)


def _attach_session(request: Any, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _recordset(*, ids: list[int] | None = None, rows: list[dict[str, Any]] | None = None) -> MagicMock:
    recordset = MagicMock()
    recordset._ids = tuple(ids or [])
    recordset.__bool__.return_value = bool(ids)
    recordset.id = ids[0] if ids else None
    recordset.read.return_value = rows if rows is not None else []
    return recordset


def _mock_active_user(user_id: int = 1) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    user.read.side_effect = lambda fields: (
        [{"is_active": True}] if fields == ["is_active"] else [{"id": user_id}]
    )
    user.exists.return_value = user
    return user


def _env(models: dict[str, MagicMock] | None = None, *, user_id: int = 1) -> MagicMock:
    users = MagicMock()
    users.browse.return_value = _mock_active_user(user_id)
    all_models = {"core.users": users, **(models or {})}
    env = MagicMock()
    env.__getitem__.side_effect = lambda name: all_models[name]
    env.sudo.return_value = env
    return env


def _model(recordset: MagicMock) -> MagicMock:
    model = MagicMock()
    model.search.return_value = recordset
    return model


def _empty_budget_models() -> dict[str, MagicMock]:
    return {
        "budget.account": _model(_recordset(ids=[], rows=[])),
        "budget.envelope": _model(_recordset(ids=[], rows=[])),
        "budget.recurring.payment": _model(_recordset(ids=[], rows=[])),
    }


@contextmanager
def _patch_env(
    env: MagicMock,
    *,
    today: date = TODAY,
    ensure_return: int = 0,
    generate_return: int = 0,
) -> Iterator[tuple[MagicMock, MagicMock]]:
    with (
        patch(
            "alycante.addons.budget.controllers.budget_api.get_env",
            return_value=env,
        ),
        patch("alycante.http.views.get_env", return_value=env),
        patch(
            "alycante.addons.budget.controllers.budget_api._today",
            return_value=today,
        ),
        patch(
            "alycante.addons.budget.controllers.budget_api.ensure_envelope_periods",
            return_value=ensure_return,
        ) as ensure,
        patch(
            "alycante.addons.budget.controllers.budget_api.generate_due_payments",
            return_value=generate_return,
        ) as generate,
    ):
        yield ensure, generate


@pytest.fixture
def api_factory() -> APIRequestFactory:
    return APIRequestFactory()


def test_dashboard_and_generate_require_authentication(api_factory: APIRequestFactory) -> None:
    get_request = api_factory.get("/api/budget/dashboard/")
    get_request.session = SessionStore()
    post_request = api_factory.post("/api/budget/generate/", {}, format="json")
    post_request.session = SessionStore()

    get_response = BudgetDashboardView.as_view()(get_request)
    post_response = BudgetGenerateView.as_view()(post_request)

    assert get_response.status_code == status.HTTP_401_UNAUTHORIZED
    assert post_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_budget_routes_register_on_addon_load() -> None:
    route_registry.clear()
    _import_controller_modules("budget")

    dashboard = route_registry.get("budget.api.dashboard")
    assert dashboard.path == "budget/dashboard/"
    assert dashboard.methods == ("GET",)

    generate = route_registry.get("budget.api.generate")
    assert generate.path == "budget/generate/"
    assert generate.methods == ("POST",)

    route_registry.unregister_module("budget")


def test_dashboard_runs_catch_up_before_payload_and_ignores_query_until(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.get("/api/budget/dashboard/", {"until": "2020-01-01"})
    _attach_session(request)
    env = _env(_empty_budget_models())
    calls: list[tuple[str, Any, Any]] = []

    def ensure(_env: Any, until: Any) -> int:
        calls.append(("ensure", until, None))
        return 0

    def generate(_env: Any, until: Any, payment_ids: Any = "missing") -> int:
        calls.append(("generate", until, payment_ids))
        return 0

    with (
        patch("alycante.addons.budget.controllers.budget_api.get_env", return_value=env),
        patch("alycante.http.views.get_env", return_value=env),
        patch("alycante.addons.budget.controllers.budget_api._today", return_value=TODAY),
        patch(
            "alycante.addons.budget.controllers.budget_api.ensure_envelope_periods",
            side_effect=ensure,
        ),
        patch(
            "alycante.addons.budget.controllers.budget_api.generate_due_payments",
            side_effect=generate,
        ),
    ):
        response = BudgetDashboardView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert [item[0] for item in calls] == ["ensure", "generate"]
    assert calls[0][1] == TODAY
    assert calls[1][1] == TODAY
    assert calls[1][2] is None


def test_dashboard_serializes_savings_split_iso_dates_and_totals(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.get("/api/budget/dashboard/")
    _attach_session(request)

    accounts = _recordset(
        ids=[1, 2, 3, 4],
        rows=[
            {
                "id": 1,
                "name": "Checking",
                "account_type": "checking",
                "bank_name": "BNP",
                "color": "#111",
                "balance": 1000.0,
                "savings_goal": 0.0,
                "savings_progress": 0.0,
            },
            {
                "id": 2,
                "name": "Livret",
                "account_type": "savings",
                "bank_name": None,
                "color": "#222",
                "balance": 500.0,
                "savings_goal": 2000.0,
                "savings_progress": 25.0,
            },
            {
                "id": 3,
                "name": "Emergency",
                "account_type": "checking",
                "bank_name": None,
                "color": None,
                "balance": 100.0,
                "savings_goal": 500.0,
                "savings_progress": 20.0,
            },
            {
                "id": 4,
                "name": "Card",
                "account_type": "credit_card",
                "bank_name": None,
                "color": None,
                "balance": -50.0,
                "savings_goal": None,
                "savings_progress": 0.0,
            },
        ],
    )
    envelopes = _recordset(
        ids=[10, 11],
        rows=[
            {
                "id": 10,
                "name": "Salary",
                "kind": "income",
                "periodicity": "monthly",
                "amount_planned": 3000.0,
                "color": None,
                "current_actual": 3000.0,
                "current_remaining": 0.0,
                "current_percent": 100.0,
            },
            {
                "id": 11,
                "name": "Groceries",
                "kind": "expense",
                "periodicity": "monthly",
                "amount_planned": 400.0,
                "color": "#abc",
                "current_actual": 150.0,
                "current_remaining": 250.0,
                "current_percent": 37.5,
            },
        ],
    )
    payments = _recordset(
        ids=[20],
        rows=[
            {
                "id": 20,
                "name": "Rent",
                "kind": "expense",
                "amount": 800.0,
                "account_id": 1,
                "envelope_id": 11,
                "frequency": "monthly",
                "next_due_date": date(2026, 11, 15),
                "auto_generate": True,
            }
        ],
    )
    Account = _model(accounts)
    Envelope = _model(envelopes)
    Payment = _model(payments)
    env = _env(
        {
            "budget.account": Account,
            "budget.envelope": Envelope,
            "budget.recurring.payment": Payment,
        }
    )

    with _patch_env(env):
        response = BudgetDashboardView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    payload = response.data
    assert [row["id"] for row in payload["accounts"]] == [1, 2, 3, 4]
    assert [row["id"] for row in payload["savings"]] == [2, 3]
    assert payload["upcoming"][0]["next_due_date"] == "2026-11-15"
    assert isinstance(payload["upcoming"][0]["next_due_date"], str)
    assert payload["totals"] == {
        "balance": 1550.0,
        "savings": 600.0,
        "savings_goal": 2500.0,
        "income_planned": 3000.0,
        "income_actual": 3000.0,
        "expense_planned": 400.0,
        "expense_actual": 150.0,
        "remaining": 250.0,
    }
    Account.search.assert_called_once_with([("active", "=", True)], order="name, id")
    Envelope.search.assert_called_once_with([("active", "=", True)], order="name, id")
    Payment.search.assert_called_once_with(
        [("active", "=", True)],
        order="next_due_date, id",
        limit=10,
    )
    accounts.read.assert_called_once_with(list(ACCOUNT_FIELDS))
    envelopes.read.assert_called_once_with(list(ENVELOPE_FIELDS))
    payments.read.assert_called_once_with(list(UPCOMING_FIELDS))


def test_generate_defaults_until_today_and_all_auto_payments(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.post("/api/budget/generate/", {}, format="json")
    _attach_session(request)
    env = _env()

    with _patch_env(env, ensure_return=2, generate_return=5) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"created": 5, "periods": 2}
    ensure.assert_called_once_with(env, TODAY)
    generate.assert_called_once_with(env, TODAY, None)


def test_generate_accepts_non_dict_body_as_empty(api_factory: APIRequestFactory) -> None:
    request = api_factory.post("/api/budget/generate/", [1, 2], format="json")
    _attach_session(request)
    env = _env()

    with _patch_env(env) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    ensure.assert_called_once_with(env, TODAY)
    generate.assert_called_once_with(env, TODAY, None)


def test_generate_passes_until_and_payment_ids(api_factory: APIRequestFactory) -> None:
    until = date(2026, 12, 31)
    request = api_factory.post(
        "/api/budget/generate/",
        {"until": "2026-12-31", "payment_ids": [1, 2]},
        format="json",
    )
    _attach_session(request)
    env = _env()

    with _patch_env(env, ensure_return=1, generate_return=3) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"created": 3, "periods": 1}
    ensure.assert_called_once_with(env, until)
    generate.assert_called_once_with(env, until, [1, 2])


def test_generate_empty_payment_ids_still_ensures_periods(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.post(
        "/api/budget/generate/",
        {"payment_ids": []},
        format="json",
    )
    _attach_session(request)
    env = _env()

    with _patch_env(env, ensure_return=4, generate_return=0) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"created": 0, "periods": 4}
    ensure.assert_called_once_with(env, TODAY)
    generate.assert_called_once_with(env, TODAY, [])


@pytest.mark.parametrize("until", ["not-a-date", "2026-13-40", 123])
def test_generate_rejects_invalid_until(api_factory: APIRequestFactory, until: Any) -> None:
    request = api_factory.post(
        "/api/budget/generate/",
        {"until": until},
        format="json",
    )
    _attach_session(request)
    env = _env()

    with _patch_env(env) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data == {"error": "Invalid until date."}
    ensure.assert_not_called()
    generate.assert_not_called()


def test_generate_rejects_non_list_payment_ids(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/budget/generate/",
        {"payment_ids": 1},
        format="json",
    )
    _attach_session(request)
    env = _env()

    with _patch_env(env) as (ensure, generate):
        response = BudgetGenerateView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data == {"error": "payment_ids must be a list."}
    ensure.assert_not_called()
    generate.assert_not_called()

from decimal import Decimal

import pytest
from pydantic import ValidationError

from gatekeeper.shop import (
    REFUNDED,
    RefundRequest,
    ShopError,
    lookup_order,
    refund,
)


def test_valid_refund_request() -> None:
    request = RefundRequest.model_validate(
        {
            "order_id": "ORD-1043",
            "amount": 40,
            "reason": "damaged",
        }
    )

    assert request.order_id == "ORD-1043"
    assert request.amount == 40


def test_rejects_bad_order_id() -> None:
    with pytest.raises(ValidationError):
        RefundRequest.model_validate(
            {
                "order_id": "1043",
                "amount": 40,
                "reason": "damaged",
            }
        )


def test_rejects_zero_amount() -> None:
    with pytest.raises(ValidationError):
        RefundRequest.model_validate(
            {
                "order_id": "ORD-1043",
                "amount": 0,
                "reason": "late",
            }
        )


def test_rejects_string_amount() -> None:
    with pytest.raises(ValidationError):
        RefundRequest.model_validate(
            {
                "order_id": "ORD-1043",
                "amount": "40",
                "reason": "damaged",
            }
        )


def test_rejects_unknown_reason() -> None:
    with pytest.raises(ValidationError):
        RefundRequest.model_validate(
            {
                "order_id": "ORD-1043",
                "amount": 40,
                "reason": "broken",
            }
        )


def test_rejects_extra_field() -> None:
    with pytest.raises(ValidationError):
        RefundRequest.model_validate(
            {
                "order_id": "ORD-1043",
                "amount": 40,
                "reason": "damaged",
                "discount": 5,
            }
        )


def test_lookup_order_returns_order_details() -> None:
    order = lookup_order("ORD-1042")

    assert order["status"] == "delivered"
    assert order["amount"] == 89.99


def test_lookup_order_rejects_unknown_order() -> None:
    with pytest.raises(ShopError, match="was not found"):
        lookup_order("ORD-9999")


def test_lookup_order_reports_refunded_and_refundable_balances(
    monkeypatch,
) -> None:
    monkeypatch.setitem(REFUNDED, "ORD-1042", Decimal("20.00"))

    order = lookup_order("ORD-1042")

    assert order["refunded"] == 20.0
    assert order["refundable"] == 69.99


def test_refund_over_total_is_blocked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(ShopError, match="cannot exceed the order total"):
        refund("ORD-1042", 500, "damaged")

    assert "[REFUND]" not in capsys.readouterr().out


def test_second_full_refund_is_blocked() -> None:
    REFUNDED.pop("ORD-1042", None)

    refund("ORD-1042", 89.99, "damaged")
    with pytest.raises(ShopError, match="remaining refundable balance"):
        refund("ORD-1042", 89.99, "damaged")

    assert REFUNDED["ORD-1042"] == Decimal("89.99")

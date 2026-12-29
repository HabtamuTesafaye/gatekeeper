from decimal import Decimal
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Order(TypedDict):
    status: str
    amount: float
    item: str


class ShopError(ValueError):
    pass


ORDERS: dict[str, Order] = {
    "ORD-1042": {
        "status": "delivered",
        "amount": 89.99,
        "item": "wireless headphones",
    },
    "ORD-1043": {
        "status": "delivered",
        "amount": 64.50,
        "item": "coffee maker",
    },
    "ORD-2210": {
        "status": "in transit",
        "amount": 19.99,
        "item": "cotton socks",
    },
    "ORD-3301": {
        "status": "delivered",
        "amount": 54.95,
        "item": "running shoes",
    },
}
REFUNDED: dict[str, Decimal] = {}


class RefundRequest(BaseModel):
    order_id: Annotated[str, Field(pattern=r"^ORD-\d{4}$")]
    amount: Annotated[float, Field(strict=True)]
    reason: Literal["damaged", "late", "wrong_item"]

    model_config = ConfigDict(extra="forbid")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Refund amount must be greater than 0.")
        return value


def lookup_order(order_id: str) -> dict[str, object]:
    order = ORDERS.get(order_id)
    if order is None:
        raise ShopError(f"Order {order_id} was not found.")

    order_total = Decimal(str(order["amount"]))
    refunded = REFUNDED.get(order_id, Decimal("0.00"))
    return {
        "order_id": order_id,
        **order,
        "refunded": float(refunded),
        "refundable": float(order_total - refunded),
    }


def validate_refund_request(data: object) -> tuple[RefundRequest, Order]:
    request = RefundRequest.model_validate(data)
    order = ORDERS.get(request.order_id)
    if order is None:
        raise ShopError(f"Order {request.order_id} was not found.")

    refund_amount = Decimal(str(request.amount))
    order_total = Decimal(str(order["amount"]))
    remaining = order_total - REFUNDED.get(
        request.order_id,
        Decimal("0.00"),
    )
    if refund_amount > remaining:
        raise ShopError(
            "Refund amount cannot exceed the order total's remaining "
            f"refundable balance of ${remaining:.2f}."
        )

    return request, order


def refund(order_id: str, amount: float, reason: str) -> dict[str, str | float]:
    request, _ = validate_refund_request(
        {
            "order_id": order_id,
            "amount": amount,
            "reason": reason,
        }
    )
    refund_amount = Decimal(str(request.amount))
    REFUNDED[request.order_id] = (
        REFUNDED.get(request.order_id, Decimal("0.00")) + refund_amount
    )
    print(
        f"[REFUND] {request.order_id} ${refund_amount:.2f} "
        f"for {request.reason}"
    )
    return {
        "status": "refund processed",
        "order_id": request.order_id,
        "amount": float(refund_amount),
        "reason": request.reason,
    }

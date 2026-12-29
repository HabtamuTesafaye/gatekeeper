from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from gatekeeper.shop import RefundRequest, lookup_order, refund


@dataclass(frozen=True)
class ToolDefinition:
    schema: dict[str, Any]
    function: Callable[..., object]


class ToolDispatchError(ValueError):
    pass


LOOKUP_ORDER_SCHEMA: dict[str, Any] = {
    "name": "lookup_order",
    "description": (
        "Look up a shop order's status, total, refunded amount, and remaining "
        "refundable balance by order ID."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "pattern": r"^ORD-\d{4}$",
            },
        },
        "required": ["order_id"],
        "additionalProperties": False,
    },
    "strict": True,
}

REFUND_SCHEMA: dict[str, Any] = {
    "name": "refund",
    "description": (
        "Refund an existing order. The amount is in dollars and the reason "
        "must be damaged, late, or wrong_item."
    ),
    "input_schema": RefundRequest.model_json_schema(),
    "strict": True,
}

TOOL_REGISTRY: dict[str, ToolDefinition] = {
    "lookup_order": ToolDefinition(LOOKUP_ORDER_SCHEMA, lookup_order),
    "refund": ToolDefinition(REFUND_SCHEMA, refund),
}

TOOL_SCHEMAS = [tool.schema for tool in TOOL_REGISTRY.values()]


def dispatch_tool(name: str, arguments: dict[str, Any]) -> object:
    tool = TOOL_REGISTRY.get(name)
    if tool is None:
        raise ToolDispatchError(f"Unknown tool: {name}")

    return tool.function(**arguments)

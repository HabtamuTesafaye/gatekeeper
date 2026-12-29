import contextlib
import io
from types import SimpleNamespace

from gatekeeper.agent import run_agent


class FakeClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, object]] = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        return next(self.responses)


def _tool_use(tool_id: str, name: str, inputs: dict[str, object]) -> object:
    return SimpleNamespace(
        type="tool_use",
        id=tool_id,
        name=name,
        input=inputs,
    )


def test_agent_marks_over_limit_refund_as_tool_error() -> None:
    client = FakeClient(
        [
            SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    _tool_use(
                        "lookup-1",
                        "lookup_order",
                        {"order_id": "ORD-1042"},
                    )
                ],
            ),
            SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    _tool_use(
                        "refund-1",
                        "refund",
                        {
                            "order_id": "ORD-1042",
                            "amount": 500,
                            "reason": "damaged",
                        },
                    )
                ],
            ),
            SimpleNamespace(
                stop_reason="end_turn",
                content=[
                    SimpleNamespace(
                        type="text",
                        text="That refund exceeds the order total.",
                    )
                ],
            ),
        ]
    )
    output = io.StringIO()

    with contextlib.redirect_stdout(output):
        run_agent("Refund ORD-1042 $500, damaged.", "Test prompt", client)

    refund_result = client.calls[2]["messages"][-1]["content"][0]
    assert refund_result["is_error"] is True
    assert "cannot exceed the order total" in refund_result["content"]
    assert "[REFUND]" not in output.getvalue()

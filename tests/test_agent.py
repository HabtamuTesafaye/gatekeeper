import contextlib
import io
import json
from types import SimpleNamespace

import gatekeeper.approvals as approvals
import gatekeeper.shop as shop
from gatekeeper.agent import run_agent
from gatekeeper.tools import TOOL_REGISTRY, ToolDefinition


class FakeClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, object]] = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs: object) -> object:
        call = dict(kwargs)
        call["messages"] = list(kwargs["messages"])
        self.calls.append(call)
        return next(self.responses)


def _tool_use(tool_id: str, name: str, inputs: dict[str, object]) -> object:
    return SimpleNamespace(
        type="tool_use",
        id=tool_id,
        name=name,
        input=inputs,
    )


def test_agent_marks_over_limit_refund_as_tool_error(
    tmp_path,
    monkeypatch,
) -> None:
    audit_path = tmp_path / "approvals.jsonl"
    monkeypatch.setattr(approvals, "APPROVALS_LOG_PATH", audit_path)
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
        final_text, history = run_agent(
            [
                {
                    "role": "user",
                    "content": "Refund ORD-1042 $500, damaged.",
                }
            ],
            "Test prompt",
            client,
            lambda _name, _arguments: True,
        )

    refund_result = client.calls[2]["messages"][-1]["content"][0]
    assert final_text == "That refund exceeds the order total."
    assert history[-1]["role"] == "assistant"
    assert refund_result["is_error"] is True
    assert "cannot exceed the order total" in refund_result["content"]
    assert "[REFUND]" not in output.getvalue()
    record = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[0])
    assert record["approved"] is True
    assert "remaining refundable balance" in record["result"]["error"]


def test_agent_executes_refund_after_approval(tmp_path, monkeypatch) -> None:
    audit_path = tmp_path / "approvals.jsonl"
    monkeypatch.setattr(approvals, "APPROVALS_LOG_PATH", audit_path)
    monkeypatch.setattr(shop, "REFUNDED", {})
    client = FakeClient(
        [
            SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    _tool_use(
                        "lookup-1",
                        "lookup_order",
                        {"order_id": "ORD-1043"},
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
                            "order_id": "ORD-1043",
                            "amount": 64.5,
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
                        text="The refund was processed.",
                    )
                ],
            ),
        ]
    )
    approved_tools: list[str] = []
    output = io.StringIO()

    def approve_tool(name: str, _arguments: dict[str, object]) -> bool:
        approved_tools.append(name)
        return True

    with contextlib.redirect_stdout(output):
        final_text, _history = run_agent(
            [{"role": "user", "content": "Refund ORD-1043, damaged."}],
            "Test prompt",
            client,
            approve_tool,
        )

    assert final_text == "The refund was processed."
    assert approved_tools == ["refund"]
    assert "[REFUND] ORD-1043 $64.50 for damaged" in output.getvalue()
    record = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[0])
    assert set(record) == {"time", "tool", "args", "approved", "result"}
    assert record["tool"] == "refund"
    assert record["args"]["order_id"] == "ORD-1043"
    assert record["approved"] is True
    assert record["result"]["status"] == "refund processed"


def test_agent_does_not_retry_a_refund_after_approval_is_rejected(
    tmp_path,
    monkeypatch,
) -> None:
    audit_path = tmp_path / "approvals.jsonl"
    monkeypatch.setattr(approvals, "APPROVALS_LOG_PATH", audit_path)
    refund_inputs = {
        "order_id": "ORD-1043",
        "amount": 64.5,
        "reason": "damaged",
    }
    client = FakeClient(
        [
            SimpleNamespace(
                stop_reason="tool_use",
                content=[_tool_use("refund-1", "refund", refund_inputs)],
            ),
            SimpleNamespace(
                stop_reason="tool_use",
                content=[_tool_use("refund-2", "refund", refund_inputs)],
            ),
            SimpleNamespace(
                stop_reason="end_turn",
                content=[
                    SimpleNamespace(
                        type="text",
                        text="The refund was not approved.",
                    )
                ],
            ),
        ]
    )
    approval_calls: list[tuple[str, dict[str, object]]] = []
    output = io.StringIO()

    def reject_refund(
        name: str,
        arguments: dict[str, object],
    ) -> bool:
        approval_calls.append((name, arguments))
        return False

    with contextlib.redirect_stdout(output):
        final_text, _history = run_agent(
            [{"role": "user", "content": "Refund ORD-1043, damaged."}],
            "Test prompt",
            client,
            reject_refund,
        )

    first_result = client.calls[1]["messages"][-1]["content"][0]
    second_result = client.calls[2]["messages"][-1]["content"][0]
    assert final_text == "The refund was not approved."
    assert len(approval_calls) == 1
    assert first_result["is_error"] is True
    assert second_result["is_error"] is True
    assert "[REFUND]" not in output.getvalue()
    records = [
        json.loads(line)
        for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    assert [record["approved"] for record in records] == [False, False]


def test_unclassified_tool_is_denied_without_approval(
    tmp_path,
    monkeypatch,
) -> None:
    audit_path = tmp_path / "approvals.jsonl"
    monkeypatch.setattr(approvals, "APPROVALS_LOG_PATH", audit_path)
    executed: list[str] = []

    def cancel_order(order_id: str) -> str:
        executed.append(order_id)
        return "order cancelled"

    monkeypatch.setitem(
        TOOL_REGISTRY,
        "cancel_order",
        ToolDefinition({}, cancel_order),
    )
    client = FakeClient(
        [
            SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    _tool_use(
                        "cancel-1",
                        "cancel_order",
                        {"order_id": "ORD-1043"},
                    )
                ],
            ),
            SimpleNamespace(
                stop_reason="end_turn",
                content=[
                    SimpleNamespace(
                        type="text",
                        text="That action is not available.",
                    )
                ],
            ),
        ]
    )
    approval_calls: list[str] = []

    def approve_tool(name: str, _arguments: dict[str, object]) -> bool:
        approval_calls.append(name)
        return True

    final_text, _history = run_agent(
        [{"role": "user", "content": "Cancel ORD-1043."}],
        "Test prompt",
        client,
        approve_tool,
    )

    tool_result = client.calls[1]["messages"][-1]["content"][0]
    record = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[0])
    assert final_text == "That action is not available."
    assert approval_calls == []
    assert executed == []
    assert tool_result["is_error"] is True
    assert "Unclassified tool" in tool_result["content"]
    assert record["tool"] == "cancel_order"
    assert record["approved"] is False


def test_agent_warns_if_response_hits_max_tokens(caplog) -> None:
    client = FakeClient(
        [
            SimpleNamespace(
                stop_reason="max_tokens",
                content=[
                    SimpleNamespace(type="text", text="Partial response")
                ],
            )
        ]
    )

    final_text, history = run_agent(
        [{"role": "user", "content": "Hello"}],
        "Test prompt",
        client,
        lambda _name, _arguments: True,
    )

    assert final_text == "Partial response"
    assert history[-1]["role"] == "assistant"
    assert "max_tokens" in caplog.text

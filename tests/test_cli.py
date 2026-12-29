import builtins

import main
import gatekeeper.shop as shop


def test_cli_accepts_multiple_messages_until_exit(monkeypatch) -> None:
    inputs = iter(["first question", "", "second question", "quit"])
    calls: list[
        tuple[
            list[dict[str, object]],
            str,
            object,
            object,
        ]
    ] = []
    client = object()

    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "Anthropic", lambda: client)
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(inputs))

    def fake_run_agent(
        messages: list[dict[str, object]],
        system_prompt: str,
        active_client: object,
        approve_tool: object,
    ) -> tuple[str, list[dict[str, object]]]:
        calls.append((list(messages), system_prompt, active_client, approve_tool))
        return "mock reply", [
            *messages,
            {"role": "assistant", "content": "mock reply"},
        ]

    monkeypatch.setattr(
        main,
        "run_agent",
        fake_run_agent,
    )

    main.main()

    assert [call[0][-1]["content"] for call in calls] == [
        "first question",
        "second question",
    ]
    assert all(call[1] == main.SYSTEM_PROMPT for call in calls)
    assert all(call[2] is client for call in calls)
    assert all(call[3] is main.approve_tool_use for call in calls)
    assert [message["role"] for message in calls[1][0]] == [
        "user",
        "assistant",
        "user",
    ]


def test_refund_requires_terminal_yes(monkeypatch, capsys) -> None:
    monkeypatch.setattr(shop, "REFUNDED", {})
    answers = iter(["maybe", "yes"])
    prompts: list[str] = []

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr(builtins, "input", fake_input)

    approved = main.approve_tool_use(
        "refund",
        {
            "order_id": "ORD-1043",
            "amount": 64.5,
            "reason": "damaged",
        },
    )

    assert approved is True
    assert len(prompts) == 2
    assert "[APPROVAL] Approved." in capsys.readouterr().out


def test_refund_is_rejected_when_terminal_answer_is_blank(
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setattr(shop, "REFUNDED", {})
    monkeypatch.setattr(builtins, "input", lambda _prompt: "")

    approved = main.approve_tool_use(
        "refund",
        {
            "order_id": "ORD-1043",
            "amount": 64.5,
            "reason": "damaged",
        },
    )

    assert approved is False
    assert "No refund was processed." in capsys.readouterr().out

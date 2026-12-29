import builtins

import main


def test_cli_accepts_multiple_messages_until_exit(monkeypatch) -> None:
    inputs = iter(["first question", "", "second question", "quit"])
    calls: list[tuple[list[dict[str, object]], str, object]] = []
    client = object()

    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "Anthropic", lambda: client)
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(inputs))

    def fake_run_agent(
        messages: list[dict[str, object]],
        system_prompt: str,
        active_client: object,
    ) -> tuple[str, list[dict[str, object]]]:
        calls.append((list(messages), system_prompt, active_client))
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
    assert [message["role"] for message in calls[1][0]] == [
        "user",
        "assistant",
        "user",
    ]

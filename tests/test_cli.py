import builtins

import main


def test_cli_accepts_multiple_messages_until_exit(monkeypatch) -> None:
    inputs = iter(["first question", "", "second question", "quit"])
    calls: list[tuple[str, str, object]] = []
    client = object()

    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "Anthropic", lambda: client)
    monkeypatch.setattr(builtins, "input", lambda _prompt: next(inputs))
    monkeypatch.setattr(
        main,
        "run_agent",
        lambda text, system_prompt, active_client: calls.append(
            (text, system_prompt, active_client)
        ),
    )

    main.main()

    assert [call[0] for call in calls] == [
        "first question",
        "second question",
    ]
    assert all(call[1] == main.SYSTEM_PROMPT for call in calls)
    assert all(call[2] is client for call in calls)

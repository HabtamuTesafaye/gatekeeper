import json
from typing import Any

from anthropic import Anthropic

from gatekeeper.tools import TOOL_SCHEMAS, dispatch_tool


MAX_TURNS = 5


def _final_text(response: Any) -> str:
    return "\n".join(
        block.text for block in response.content if block.type == "text"
    ).strip()


def run_agent(
    user_text: str,
    system_prompt: str,
    client: Anthropic,
) -> str:
    if not user_text.strip():
        raise ValueError("user_text must not be empty.")

    messages: list[dict[str, Any]] = [
        {"role": "user", "content": user_text},
    ]

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model="claude-haiku-5-5",
            max_tokens=1000,
            system=system_prompt,
            tools=TOOL_SCHEMAS,
            tool_choice={"type": "auto"},
            messages=messages,
        )

        if response.stop_reason != "tool_use":
            final_text = _final_text(response)
            if not final_text:
                raise RuntimeError(
                    "The assistant finished without returning a text response."
                )
            print(final_text)
            return final_text

        tool_uses = [
            block for block in response.content if block.type == "tool_use"
        ]
        if not tool_uses:
            raise RuntimeError(
                "The assistant requested tools but returned no tool-use blocks."
            )

        messages.append({"role": "assistant", "content": response.content})
        tool_results: list[dict[str, Any]] = []

        for tool_use in tool_uses:
            print(f"[TOOL] Running {tool_use.name}")
            try:
                result = dispatch_tool(tool_use.name, tool_use.input)
                result_content = json.dumps(result, ensure_ascii=False)
                is_error = False
            except (TypeError, ValueError) as error:
                result_content = str(error)
                is_error = True

            tool_result: dict[str, Any] = {
                "type": "tool_result",
                "tool_use_id": tool_use.id,
                "content": result_content,
            }
            if is_error:
                tool_result["is_error"] = True
            tool_results.append(tool_result)

        messages.append({"role": "user", "content": tool_results})

    final_text = (
        "I'm sorry, I couldn't complete that request within the allowed steps. "
        "Please try again."
    )
    print(final_text)
    return final_text

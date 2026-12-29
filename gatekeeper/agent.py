import json
import logging
from collections.abc import Callable
from typing import Any, Protocol

from gatekeeper.tools import TOOL_SCHEMAS, dispatch_tool


MAX_TURNS = 5
MODEL = "claude-haiku-5-5"


class MessagesClient(Protocol):
    @property
    def messages(self) -> Any: ...


def _final_text(response: Any) -> str:
    return "\n".join(
        block.text for block in response.content if block.type == "text"
    ).strip()


def run_agent(
    messages: list[dict[str, Any]],
    system_prompt: str,
    client: MessagesClient,
    approve_tool: Callable[[str, dict[str, Any]], bool],
) -> tuple[str, list[dict[str, Any]]]:
    if not messages or messages[-1].get("role") != "user":
        raise ValueError("messages must end with a user message.")

    conversation = list(messages)
    refund_approval_denied = False

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1000,
            system=system_prompt,
            tools=TOOL_SCHEMAS,
            tool_choice={"type": "auto"},
            messages=conversation,
        )

        if response.stop_reason == "max_tokens":
            logging.warning(
                "The assistant response reached max_tokens and may be truncated."
            )

        if response.stop_reason != "tool_use":
            final_text = _final_text(response)
            if not final_text:
                raise RuntimeError(
                    "The assistant finished without returning a text response."
                )
            conversation.append(
                {"role": "assistant", "content": response.content}
            )
            return final_text, conversation

        tool_uses = [
            block for block in response.content if block.type == "tool_use"
        ]
        if not tool_uses:
            raise RuntimeError(
                "The assistant requested tools but returned no tool-use blocks."
            )

        conversation.append({"role": "assistant", "content": response.content})
        tool_results: list[dict[str, Any]] = []

        for tool_use in tool_uses:
            print(f"[TOOL] {tool_use.name} {tool_use.input}")
            try:
                approved = (
                    False
                    if tool_use.name == "refund" and refund_approval_denied
                    else approve_tool(tool_use.name, tool_use.input)
                )
                if approved:
                    result = dispatch_tool(tool_use.name, tool_use.input)
                    result_content = json.dumps(result, ensure_ascii=False)
                    is_error = False
                else:
                    if tool_use.name == "refund":
                        refund_approval_denied = True
                    result_content = (
                        f"The {tool_use.name} request was not approved; "
                        "no action was taken."
                    )
                    is_error = True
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

        conversation.append({"role": "user", "content": tool_results})

    final_text = (
        "I'm sorry, I couldn't complete that request within the allowed steps. "
        "Please try again."
    )
    conversation.append({"role": "assistant", "content": final_text})
    return final_text, conversation

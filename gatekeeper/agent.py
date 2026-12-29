import json
import logging
from collections.abc import Callable
from typing import Any, Protocol

from gatekeeper.approvals import (
    RISKY_TOOLS,
    SAFE_TOOLS,
    append_approval_log,
)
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


def _dispatch_tool_use(
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[str, bool, object]:
    try:
        result = dispatch_tool(tool_name, arguments)
        return json.dumps(result, ensure_ascii=False), False, result
    except (TypeError, ValueError) as error:
        error_text = str(error)
        return error_text, True, {"error": error_text}


def _execute_tool_use(
    tool_name: str,
    arguments: dict[str, Any],
    approve_tool: Callable[[str, dict[str, Any]], bool],
    denied_risky_tools: set[str],
) -> tuple[str, bool]:
    if tool_name in RISKY_TOOLS:
        if tool_name in denied_risky_tools:
            append_approval_log(
                tool_name,
                arguments,
                False,
                "denied after a previous rejection",
            )
            return "The request was not approved; no action was taken.", True

        try:
            approved = approve_tool(tool_name, arguments)
        except (TypeError, ValueError) as error:
            append_approval_log(
                tool_name,
                arguments,
                False,
                f"approval failed: {error}",
            )
            return str(error), True

        if not approved:
            denied_risky_tools.add(tool_name)
            append_approval_log(
                tool_name,
                arguments,
                False,
                "rejected by the operator",
            )
            return "The request was not approved; no action was taken.", True

        result_content, is_error, result = _dispatch_tool_use(
            tool_name,
            arguments,
        )
        append_approval_log(
            tool_name,
            arguments,
            True,
            result,
        )
        return result_content, is_error

    if tool_name in SAFE_TOOLS:
        result_content, is_error, _result = _dispatch_tool_use(
            tool_name,
            arguments,
        )
        return result_content, is_error

    append_approval_log(
        tool_name,
        arguments,
        False,
        "denied: tool is not classified",
    )
    return f"Unclassified tool '{tool_name}' was denied.", True


def run_agent(
    messages: list[dict[str, Any]],
    system_prompt: str,
    client: MessagesClient,
    approve_tool: Callable[[str, dict[str, Any]], bool],
) -> tuple[str, list[dict[str, Any]]]:
    if not messages or messages[-1].get("role") != "user":
        raise ValueError("messages must end with a user message.")

    conversation = list(messages)
    denied_risky_tools: set[str] = set()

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
            result_content, is_error = _execute_tool_use(
                tool_use.name,
                tool_use.input,
                approve_tool,
                denied_risky_tools,
            )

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

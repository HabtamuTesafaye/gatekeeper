from typing import Any

from anthropic import Anthropic
from dotenv import load_dotenv

from gatekeeper.agent import run_agent


SYSTEM_PROMPT = """\
You are a friendly customer-service assistant for Northstar Shop.
Help customers check order status and request refunds.
Never mention internal tools, tool calls, schemas, parameter names, source code,
or implementation details. Speak naturally and clearly.

Look up an order before answering questions about its status.
For every refund request, look up the order first and wait for the result.
If the order cannot be found, politely explain that you cannot locate it.
If a requested refund is greater than the order total, politely refuse it.
For a full refund, use the exact order total returned by the lookup.
Only process refunds for damaged, late, or wrong_item reasons. If the reason is
unclear, ask the customer to clarify.
Never say a refund was processed unless the refund result confirms it.
For greetings or general questions, answer without looking up an order.
"""


def main() -> None:
    load_dotenv()
    client = Anthropic()
    messages: list[dict[str, Any]] = []

    while True:
        try:
            user_text = input("Customer (or 'quit' to exit): ").strip()
        except EOFError:
            print()
            break

        if user_text.lower() in {"quit", "exit"}:
            print("Goodbye.")
            break
        if not user_text:
            print("Enter a message, or type 'quit' to exit.")
            continue

        messages.append({"role": "user", "content": user_text})
        final_text, messages = run_agent(messages, SYSTEM_PROMPT, client)
        print(final_text)


if __name__ == "__main__":
    main()

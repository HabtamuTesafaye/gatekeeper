import json
from decimal import Decimal
from typing import Any

from anthropic import Anthropic
from dotenv import load_dotenv

from gatekeeper.agent import run_agent
from gatekeeper.shop import validate_refund_request


SYSTEM_PROMPT = """\
You are a friendly customer-service assistant for Northstar Shop.
Help customers check order status and request refunds.
Never mention internal tools, tool calls, schemas, parameter names, source code,
or implementation details. Speak naturally and clearly.

Look up an order before answering questions about its status.
For every refund request, look up the order first and wait for the result.
If the order cannot be found, politely explain that you cannot locate it.
Use the latest lookup's refundable balance when evaluating refund requests;
never rely on conversation history for the remaining refundable amount.
If a requested refund is greater than that balance, politely refuse it.
For a full refund, use the exact refundable balance returned by the lookup.
Refunds require approval from the terminal operator before processing. If
approval is declined, respond exactly: "I'm sorry, I can't process that refund."
Do not mention approval, the operator, retrying or resubmitting, or contacting
support. You are Northstar Shop's support assistant; do not refer the customer
to another support team. Internally, do not request the refund tool again
during the current response.
Only process refunds for damaged, late, or wrong_item reasons. If the reason is
unclear, ask the customer to clarify.
Never say a refund was processed unless the refund result confirms it.
For greetings or general questions, answer without looking up an order.
"""


def approve_tool_use(tool_name: str, arguments: dict[str, Any]) -> bool:
    if tool_name == "refund":
        request, order = validate_refund_request(arguments)
        order_total = Decimal(str(order["amount"]))
        refund_amount = Decimal(str(request.amount))
        description = (
            f"{request.order_id} {order['item']}: "
            f"${refund_amount:.2f} of ${order_total:.2f} for {request.reason}"
        )
        prompt = "Approve refund? [y/N]: "
    else:
        description = f"{tool_name}: {json.dumps(arguments, ensure_ascii=False)}"
        prompt = f"Approve {tool_name}? [y/N]: "

    print(f"\n[APPROVAL] {description}.")

    while True:
        try:
            answer = input(prompt).strip().lower()
        except EOFError:
            print("\n[APPROVAL] No approval received; refund not processed.")
            return False

        if answer in {"y", "yes"}:
            print("[APPROVAL] Approved.")
            return True
        if answer in {"", "n", "no"}:
            print("[APPROVAL] Rejected. No refund was processed.")
            return False
        print("Please enter y or n.")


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
        final_text, messages = run_agent(
            messages,
            SYSTEM_PROMPT,
            client,
            approve_tool_use,
        )
        print(final_text)


if __name__ == "__main__":
    main()

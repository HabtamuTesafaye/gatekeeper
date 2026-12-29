# Gatekeeper

Gatekeeper is a customer-support agent for an online shop that looks up orders
and handles simulated refund requests, with a code-enforced refund limit and
terminal approval before a refund is processed.

## Setup

Use Python 3.10 or newer. From the project root, create and activate a virtual
environment, then install the project:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Create a local `.env` and add your Anthropic API key:

```bash
cp .env.example .env
```

The `.env` file is ignored by Git.

If you have the [Task CLI](https://taskfile.dev/installation), the equivalent
shortcuts are `task install`, `task run`, and `task test`. They use the
project-local `.venv`.

## Run

```bash
python main.py
```

Enter customer messages at the prompt. Conversation history is kept between
questions; type `quit` or `exit` to leave. The agent can make up to five
tool-use rounds. Refunds are simulated: they print a `[REFUND]` line, and no
payment is made. Before a refund is executed, the terminal asks the operator
to approve or reject it. Only `y` or `yes` approves; a blank answer or `n`
rejects it.
Risky tool decisions are appended to the local, Git-ignored `approvals.jsonl`.
Order lookups include the refunded total and remaining refundable balance, so
the agent doesn't rely on chat history to prevent a duplicate refund. Refunded
totals are tracked in memory and reset when the CLI exits.

### Example

Illustrative exchange (the refund is simulated):

```text
Customer: Refund $500 for ORD-1042; the headphones arrived damaged.
Northstar Shop: The order total is $89.99, so I can't refund $500.
Customer: Yes, do the $89.99.
[APPROVAL] ORD-1042 wireless headphones: $89.99 of $89.99 for damaged.
Approve refund? [y/N]: y
[REFUND] ORD-1042 $89.99 for damaged
Northstar Shop: I've processed the $89.99 refund.
```

## What I learned

- Strict tool use guarantees the input's shape, not its business validity. The
  refund-over-total check lives in shop code and is unit-tested.
- In live tests, Claude sometimes refused an over-limit refund before calling
  the refund tool. A forced-tool test proves the code guard works independently
  of the model's judgment.
- The model can request tools, but code dispatches only names in a fixed
  registry.

## Tests

With the virtual environment active:

```bash
pytest -q
```

Or run `task test` if the Task CLI is installed.

## Roadmap

| Version | Scope |
| --- | --- |
| v0.1 | Shop agent, fixed tool registry, refund amount guard, simulated refunds. |
| v0.2 (current) | Terminal approval, in-process cumulative refund limits, and an append-only approval log. |
| v0.5 | Queue approval requests and notify the owner asynchronously. |

Imports flow one way: `main` → `gatekeeper.agent` → `gatekeeper.tools` →
`gatekeeper.shop`. The shop domain does not import the Anthropic SDK.

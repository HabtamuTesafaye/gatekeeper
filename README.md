# Gatekeeper v0.1

A small shop-support agent with a package boundary between the generic agent
loop, tool registry, and shop domain.

## Setup

Use Python 3.10 or newer and install the [Task CLI](https://taskfile.dev/installation).
From the Gatekeeper project root, run:

```bash
task install
```

This reuses the shared course environment at `../.venv` and installs Gatekeeper
there. Project dependencies are shared with the other course projects.

Create a local `.env` from the safe example and add your API key:

```bash
cp .env.example .env
```

Then set `ANTHROPIC_API_KEY` in `.env`. The real `.env` file is ignored by Git.

## Run

```bash
task run
```

Enter customer messages at the prompt. The CLI stays open for more questions;
type `quit` or `exit` to leave. Each question starts a new agent conversation.
The agent can make up to five tool-use rounds, prints each local tool run, and
then prints its customer-facing reply. Refunds are simulated and only print a
`[REFUND]` line; no payment is made.
For v0.2, add approval before processing refunds, report pending refunds as
awaiting approval, and track refunded totals to prevent duplicate refunds.

## Tests

```bash
task test
```

`task run` and `task test` run `task install` first and use the shared
environment's Python directly; manual activation is unnecessary.

Imports flow one way: `main` → `gatekeeper.agent` → `gatekeeper.tools` →
`gatekeeper.shop`. The shop domain does not import the Anthropic SDK.

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SAFE_TOOLS: frozenset[str] = frozenset({"lookup_order"})
RISKY_TOOLS: frozenset[str] = frozenset({"refund"})
APPROVALS_LOG_PATH = Path(__file__).resolve().parent.parent / "approvals.jsonl"


def append_approval_log(
    tool_name: str,
    arguments: dict[str, Any],
    approved: bool,
    result: object,
) -> None:
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "tool": tool_name,
        "args": arguments,
        "approved": approved,
        "result": result,
    }
    with APPROVALS_LOG_PATH.open("a", encoding="utf-8") as audit_file:
        audit_file.write(json.dumps(record, ensure_ascii=False) + "\n")

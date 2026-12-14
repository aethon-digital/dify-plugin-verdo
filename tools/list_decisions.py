from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.params import split_list, text
from utils.tooling import run

STATUSES = (
    "draft", "active", "decided", "implemented", "stalled",
    "superseded", "reversed", "cancelled", "rejected",
)


def list_decisions(client: VerdoClient, params: dict[str, Any]):
    statuses = [s.lower() for s in split_list(params.get("status"))]
    unknown = [s for s in statuses if s not in STATUSES]
    if unknown:
        raise VerdoError(f"Unknown status {', '.join(unknown)}. Use: {', '.join(STATUSES)}.")
    _, data = client.request("GET", "/zapier/decisions/search", params={
        "query": text(params.get("query")),
        "lifecycle_status": ",".join(statuses),
        "tags": ",".join(split_list(params.get("tags"))),
        "source_agent": text(params.get("source_agent")),
    })
    decisions = data.get("decisions") or []
    n = len(decisions)
    summary = f"Found {n} decision{'' if n == 1 else 's'}" + (" (Verdo returns at most 25, newest first)" if n >= 25 else "")
    return summary, {"decisions": decisions}


class ListDecisionsTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: list_decisions(client, tool_parameters))

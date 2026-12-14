from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.params import bounded_int, text
from utils.tooling import run


def search(client: VerdoClient, params: dict[str, Any]):
    query = text(params.get("query"))
    if not query:
        raise VerdoError("Give words from the question to search for.")
    limit = bounded_int(params.get("limit"), "Limit", 1, 10)
    _, data = client.request("GET", "/zapier/decisions/precedent", params={"query": query, "limit": limit})
    n = len(data.get("decisions") or [])
    summary = (
        f"Found {n} past decision{'' if n == 1 else 's'}. "
        "These are records for reference, not approval to act now (execution_authorized is false)."
    )
    return summary, data


class SearchPastDecisionsTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: search(client, tool_parameters))

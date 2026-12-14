from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient
from utils.tooling import run


def get(client: VerdoClient, params: dict[str, Any]):
    path = client.decision_path("/zapier/decisions", params.get("decision_id"))
    _, data = client.request("GET", path)
    decision = data.get("decision") or {}
    ident = decision.get("decision_id") or params.get("decision_id")
    status = decision.get("status") or "unknown"
    outcome = decision.get("outcome")
    summary = f"Decision {ident} is {status}" + (f": {outcome}" if outcome else "")
    return summary, decision


class GetDecisionTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: get(client, tool_parameters))

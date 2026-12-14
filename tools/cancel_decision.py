from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.params import text
from utils.tooling import run

MAX_REASON = 500


def cancel(client: VerdoClient, params: dict[str, Any]):
    path = client.decision_path("/v1/decisions", params.get("decision_id"), "/cancel")
    reason = text(params.get("reason"))
    if len(reason) > MAX_REASON:
        raise VerdoError(f"Keep the reason to {MAX_REASON} characters or fewer.")
    _, data = client.request("POST", path, body={"reason": reason} if reason else {})
    return f"Decision {data.get('id')} is now {data.get('status')}. Cancelling decides nothing.", data


class CancelDecisionTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: cancel(client, tool_parameters))

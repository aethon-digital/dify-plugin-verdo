from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.params import check_title, parse_options, text
from utils.tooling import run


def build_body(params: dict[str, Any]) -> dict[str, Any]:
    # POST /api/v1/decisions/{id}/edit accepts title, description and options only.
    body: dict[str, Any] = {}
    title = check_title(params.get("question"), required=False)
    if title:
        body["title"] = title
    description = text(params.get("description"))
    if description:
        body["description"] = description
    if text(params.get("options")):
        body["options"] = parse_options(params.get("options"))
    if not body:
        raise VerdoError("Give at least one change: a new question, description or options.")
    return body


def edit(client: VerdoClient, params: dict[str, Any]):
    path = client.decision_path("/v1/decisions", params.get("decision_id"), "/edit")
    _, data = client.request("POST", path, body=build_body(params))
    ident = data.get("id")
    if not data.get("changed"):
        return f"Decision {ident} already matched; nothing changed.", data
    voided = data.get("votes_voided") or 0
    tail = f"; {voided} vote{'' if voided == 1 else 's'} cleared, so people vote again" if voided else ""
    return f"Updated decision {ident}{tail}.", data


class EditDecisionTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: edit(client, tool_parameters))

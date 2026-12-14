from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.params import bounded_int, check_title, parse_options, split_list, text
from utils.tooling import run

SOURCE_AGENT = "dify"
MAX_TAGS = 20
MAX_IDEMPOTENCY_KEY = 128


def build_body(params: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": check_title(params.get("question"), required=True),
        "options": parse_options(params.get("options")),
        "source_agent": SOURCE_AGENT,
    }
    deadline = bounded_int(params.get("deadline_hours"), "Deadline (hours)", 1, 720)
    if deadline is not None:
        body["deadline_hours"] = deadline
    participants = split_list(params.get("participants"))
    if participants:
        body["participants"] = participants
    key = text(params.get("idempotency_key"))
    if key:
        if len(key) > MAX_IDEMPOTENCY_KEY:
            raise VerdoError(f"Keep the idempotency key to {MAX_IDEMPOTENCY_KEY} characters or fewer.")
        body["idempotency_key"] = key
    mode = text(params.get("authority_mode"))
    if mode:
        body["authority_mode"] = mode
    channel = text(params.get("channel_id"))
    if channel:
        body["channel_id"] = channel
    tags = split_list(params.get("tags"))
    if tags:
        if len(tags) > MAX_TAGS:
            raise VerdoError(f"Use at most {MAX_TAGS} tags.")
        body["tags"] = tags
    return body


def create(client: VerdoClient, params: dict[str, Any]):
    body = build_body(params)
    # 402: the decision exists but Verdo did not send it (the workspace's plan refused activation).
    status, data = client.request("POST", "/zapier/decisions", body=body, allow_status=(402,))
    decision_id = data.get("id")
    if status == 402:
        reason = data.get("message") or "the workspace's plan did not allow sending it"
        if not data.get("created") or not decision_id:
            raise VerdoError(reason, status, data)
        return (
            f"Decision {decision_id} was created, but nobody was notified: {reason}",
            data,
        )
    if data.get("replayed"):
        return f"Returned the open decision {decision_id} for this idempotency key: {data.get('url')}", data
    summary = f"Opened decision {decision_id}: {data.get('url')}. People decide in Verdo; check back with get_decision."
    if data.get("channel_post") == "failed":
        summary += " The Slack post failed, so check that Verdo's Slack app is in the channel."
    return summary, data


class CreateDecisionTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: create(client, tool_parameters))

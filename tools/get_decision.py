from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError
from utils.tooling import run

# `outcome` is the 30-day outcome review verdict (how the decision worked out). The
# option people chose is `outcome_option_id`; the read returns no option labels with
# IDs, so the label comes from the decision's precedent record (`winner`).
REVIEW_NOTE = "This says how the decision worked out, not which option won."


def _winner(client: VerdoClient, ident: str) -> str | None:
    try:
        _, data = client.request("GET", client.decision_path("/zapier/decisions", ident, "/precedent"))
    except VerdoError:
        return None
    winner = (data.get("precedent") or {}).get("winner")
    return winner if isinstance(winner, str) and winner.strip() else None


def _score(breakdown: Any, label: str) -> str:
    """'(1 to 0)': the chosen option's votes to the highest of the others."""
    if not isinstance(breakdown, list):
        return ""
    counts = [(b.get("option"), b.get("votes")) for b in breakdown if isinstance(b, dict)]
    mine = [v for o, v in counts if o == label and isinstance(v, int)]
    if not mine:
        return ""
    others = [v for o, v in counts if o != label and isinstance(v, int)]
    return f" ({mine[0]} to {max(others, default=0)})"


def get(client: VerdoClient, params: dict[str, Any]):
    path = client.decision_path("/zapier/decisions", params.get("decision_id"))
    _, data = client.request("GET", path)
    decision = data.get("decision") or {}
    ident = decision.get("decision_id") or params.get("decision_id")
    status = decision.get("status") or "unknown"
    chosen = decision.get("outcome_option_id")

    if not chosen:
        summary = f"Decision {ident} is {status}."
    else:
        label = _winner(client, ident)
        if label is None:
            summary = (f"Decision {ident} is {status}. The winning option's name is not available; "
                       f"its ID is outcome_option_id ({chosen}).")
        else:
            score = _score(decision.get("vote_breakdown"), label)
            if status == "decided":
                summary = f"Decision {ident}. Decided: {label}{score}."
            else:
                summary = f"Decision {ident} is {status}. Chosen option: {label}{score}."

    outcome = decision.get("outcome")
    if outcome:
        summary += f" 30-day outcome review: {outcome}. {REVIEW_NOTE}"
    return summary, decision


class GetDecisionTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield from run(self, lambda client: get(client, tool_parameters))

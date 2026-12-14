"""Offline tests: requests is mocked, so nothing reaches verdo.ink."""

from __future__ import annotations

import re
from pathlib import Path
from unittest import mock

import pytest
import requests
import yaml
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from provider.verdo import VerdoProvider
from tools.cancel_decision import CancelDecisionTool
from tools.create_decision import CreateDecisionTool
from tools.edit_decision import EditDecisionTool
from tools.get_decision import GetDecisionTool
from tools.list_decisions import ListDecisionsTool
from tools.search_past_decisions import SearchPastDecisionsTool
from utils.params import split_list

ROOT = Path(__file__).resolve().parents[1]
KEY = "vdok_test_0123456789"
BASE = "https://verdo.ink/api"


class FakeResponse:
    def __init__(self, status: int, body):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("no body")
        return self._body


@pytest.fixture
def http():
    """Patch requests.Session.request; returns the mock so a test sets replies and reads calls."""
    with mock.patch.object(requests.Session, "request", autospec=True) as m:
        m.return_value = FakeResponse(200, {})
        yield m


def call(m, i=0):
    """(session, method, url, kwargs) of the i-th request."""
    args, kwargs = m.call_args_list[i]
    session, method, url = args
    return session, method, url, kwargs


def invoke(tool_cls, params):
    tool = tool_cls.from_credentials({"api_key": KEY})
    messages = list(tool.invoke(params))
    texts = [m.message.text for m in messages if m.type.value == "text"]
    jsons = [m.message.json_object for m in messages if m.type.value == "json"]
    return texts, jsons


# ── credential check ─────────────────────────────────────────────────────────

def test_credentials_pass_on_200(http):
    http.return_value = FakeResponse(200, {"workspace_id": "w1", "workspace_name": "Ops"})
    VerdoProvider().validate_credentials({"api_key": KEY})
    session, method, url, _ = call(http)
    assert (method, url) == ("GET", f"{BASE}/zapier/auth/test")
    assert session.headers["X-Api-Key"] == KEY


def test_credentials_401_raises_without_echoing_the_key(http):
    http.return_value = FakeResponse(401, {"error": "invalid or missing API key", "message": "bad"})
    with pytest.raises(ToolProviderCredentialValidationError) as e:
        VerdoProvider().validate_credentials({"api_key": KEY})
    assert str(e.value) == "Verdo rejected this API key."
    assert KEY not in str(e.value)


def test_credentials_403_says_the_plan_lapsed(http):
    http.return_value = FakeResponse(403, {"error": "workspace_read_only", "message": "read only"})
    with pytest.raises(ToolProviderCredentialValidationError, match="plan has lapsed"):
        VerdoProvider().validate_credentials({"api_key": KEY})


def test_credentials_empty_key_raises_before_any_request(http):
    with pytest.raises(ToolProviderCredentialValidationError):
        VerdoProvider().validate_credentials({"api_key": "  "})
    http.assert_not_called()


# ── options parsing ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("Approve\nReject\nDefer", ["Approve", "Reject", "Defer"]),
    ("Approve, Reject ,Defer", ["Approve", "Reject", "Defer"]),
    ("Yes, ship it\nNo\r\n\nLater", ["Yes, ship it", "No", "Later"]),  # mixed: lines win, commas kept
    ('["A", " B ", ""]', ["A", "B"]),
    (None, []),
])
def test_split_list(raw, expected):
    assert split_list(raw) == expected


# ── create_decision ──────────────────────────────────────────────────────────

def test_create_sends_the_decision_with_source_agent_dify(http):
    http.return_value = FakeResponse(201, {"id": "d1", "url": "https://verdo.ink/dashboard/d/d1", "created": True, "replayed": False})
    texts, jsons = invoke(CreateDecisionTool, {
        "question": "Approve the Q1 vendor contract?",
        "options": "Approve\nReject\nDefer",
        "deadline_hours": 24.0,
        "participants": "sarah@example.com, lee@example.com",
        "idempotency_key": "purchase-req-1042",
        "authority_mode": "majority",
        "channel_id": "C0123456789",
        "tags": "finance, ops",
    })
    session, method, url, kwargs = call(http)
    assert (method, url) == ("POST", f"{BASE}/zapier/decisions")
    assert session.headers["X-Api-Key"] == KEY
    assert kwargs["timeout"] == 15
    assert kwargs["json"] == {
        "title": "Approve the Q1 vendor contract?",
        "options": ["Approve", "Reject", "Defer"],
        "source_agent": "dify",
        "deadline_hours": 24,
        "participants": ["sarah@example.com", "lee@example.com"],
        "idempotency_key": "purchase-req-1042",
        "authority_mode": "majority",
        "channel_id": "C0123456789",
        "tags": ["finance", "ops"],
    }
    assert "method" not in kwargs["json"]
    assert texts[0].startswith("Opened decision d1")
    assert jsons[0]["id"] == "d1"


def test_create_always_sends_source_agent_dify_even_if_asked_otherwise(http):
    http.return_value = FakeResponse(201, {"id": "d1", "url": "u"})
    invoke(CreateDecisionTool, {"question": "Q?", "options": "A,B", "source_agent": "someone-else"})
    assert call(http)[3]["json"]["source_agent"] == "dify"


@pytest.mark.parametrize("options", ["Only one", ",".join(f"O{i}" for i in range(11)), ""])
def test_create_rejects_bad_option_counts_before_any_request(http, options):
    texts, jsons = invoke(CreateDecisionTool, {"question": "Q?", "options": options})
    http.assert_not_called()
    assert "2 to 10 options" in texts[0]
    assert jsons == []


def test_create_rejects_a_long_question_before_any_request(http):
    texts, _ = invoke(CreateDecisionTool, {"question": "x" * 141, "options": "A,B"})
    http.assert_not_called()
    assert "140 characters" in texts[0]


def test_create_reports_an_idempotent_replay(http):
    http.return_value = FakeResponse(200, {"id": "d1", "url": "u", "created": False, "replayed": True})
    texts, _ = invoke(CreateDecisionTool, {"question": "Q?", "options": "A,B", "idempotency_key": "k"})
    assert call(http)[3]["json"]["idempotency_key"] == "k"
    assert texts[0].startswith("Returned the open decision d1")


def test_create_402_with_created_true_says_nobody_was_notified(http):
    http.return_value = FakeResponse(402, {"error": "agent_spend_cap_reached", "message": "The monthly cap is reached.", "id": "d1", "created": True, "sent": False})
    texts, jsons = invoke(CreateDecisionTool, {"question": "Q?", "options": "A,B"})
    assert texts[0] == "Decision d1 was created, but nobody was notified: The monthly cap is reached."
    assert jsons[0]["sent"] is False


def test_create_402_without_a_decision_is_an_error(http):
    http.return_value = FakeResponse(402, {"error": "x", "message": "Plan refused."})
    texts, jsons = invoke(CreateDecisionTool, {"question": "Q?", "options": "A,B"})
    assert texts == ["Verdo error: Plan refused."]
    assert jsons == []


# ── each tool: method, path, header ─────────────────────────────────────────

@pytest.mark.parametrize("tool_cls, params, reply, method, path, extra", [
    (GetDecisionTool, {"decision_id": "d 1"}, {"decision": {"decision_id": "d 1", "status": "decided", "outcome": "Approve"}},
     "GET", "/zapier/decisions/d%201", {}),
    (ListDecisionsTool, {"query": "vendor", "status": "active, decided", "tags": "finance", "source_agent": "dify"}, {"decisions": [{"decision_id": "a"}]},
     "GET", "/zapier/decisions/search", {"params": {"query": "vendor", "lifecycle_status": "active,decided", "tags": "finance", "source_agent": "dify"}}),
    (SearchPastDecisionsTool, {"query": "vendor", "limit": 3}, {"decisions": [], "execution_authorized": False},
     "GET", "/zapier/decisions/precedent", {"params": {"query": "vendor", "limit": 3}}),
    (CancelDecisionTool, {"decision_id": "d1", "reason": "Duplicate"}, {"id": "d1", "status": "cancelled"},
     "POST", "/v1/decisions/d1/cancel", {"json": {"reason": "Duplicate"}}),
    (EditDecisionTool, {"decision_id": "d1", "question": "Ship v2?", "options": "Yes\nNo"}, {"id": "d1", "changed": True, "votes_voided": 2},
     "POST", "/v1/decisions/d1/edit", {"json": {"title": "Ship v2?", "options": ["Yes", "No"]}}),
])
def test_each_tool_calls_the_right_route(http, tool_cls, params, reply, method, path, extra):
    http.return_value = FakeResponse(200, reply)
    texts, jsons = invoke(tool_cls, params)
    session, m, url, kwargs = call(http)
    assert (m, url) == (method, BASE + path)
    assert session.headers["X-Api-Key"] == KEY
    assert kwargs["timeout"] == 15
    for k, v in extra.items():
        assert kwargs[k] == v
    assert len(texts) == 1 and len(jsons) == 1


def test_summaries(http):
    http.return_value = FakeResponse(200, {"decision": {"decision_id": "d1", "status": "active"}})
    assert invoke(GetDecisionTool, {"decision_id": "d1"})[0] == ["Decision d1 is active."]
    http.return_value = FakeResponse(200, {"decisions": [{}, {}], "execution_authorized": False})
    assert "not approval to act" in invoke(SearchPastDecisionsTool, {"query": "q"})[0][0]
    http.return_value = FakeResponse(200, {"id": "d1", "changed": True, "votes_voided": 2})
    assert invoke(EditDecisionTool, {"decision_id": "d1", "question": "Q?"})[0] == ["Updated decision d1; 2 votes cleared, so people vote again."]
    http.return_value = FakeResponse(200, {"id": "d1", "status": "cancelled"})
    assert invoke(CancelDecisionTool, {"decision_id": "d1"})[0] == ["Decision d1 is now cancelled. Cancelling decides nothing."]
    assert call(http, 3)[3]["json"] == {}


# ── get_decision: name the winning option ───────────────────────────────────

DECIDED = {
    "decision_id": "d1",
    "status": "decided",
    "outcome": None,
    "outcome_option_id": "opt-2",
    "vote_breakdown": [{"option": "Wait a week", "votes": 0}, {"option": "Submit this week", "votes": 1}],
}


def test_get_decided_names_the_winner_with_the_vote_count(http):
    http.side_effect = [
        FakeResponse(200, {"decision": DECIDED}),
        FakeResponse(200, {"precedent": {"id": "d1", "winner": "Submit this week", "vote_counts": []}}),
    ]
    texts, jsons = invoke(GetDecisionTool, {"decision_id": "d1"})
    assert texts == ["Decision d1. Decided: Submit this week (1 to 0)."]
    assert jsons == [DECIDED]  # the JSON message is the decision, unchanged
    assert call(http, 1)[1:3] == ("GET", BASE + "/zapier/decisions/d1/precedent")


def test_get_labels_outcome_as_the_review_not_the_winner(http):
    reviewed = {**DECIDED, "outcome": "worked"}
    http.side_effect = [
        FakeResponse(200, {"decision": reviewed}),
        FakeResponse(200, {"precedent": {"winner": "Submit this week"}}),
    ]
    text = invoke(GetDecisionTool, {"decision_id": "d1"})[0][0]
    assert text.startswith("Decision d1. Decided: Submit this week (1 to 0).")
    assert "30-day outcome review: worked" in text
    assert "not which option won" in text


def test_get_still_answers_when_the_winner_lookup_fails(http):
    http.side_effect = [FakeResponse(200, {"decision": DECIDED}), FakeResponse(404, {"error": "not_found"})]
    texts, jsons = invoke(GetDecisionTool, {"decision_id": "d1"})
    assert texts == ["Decision d1 is decided. The winning option's name is not available; its ID is outcome_option_id (opt-2)."]
    assert jsons == [DECIDED]


def test_get_without_a_chosen_option_makes_one_request(http):
    http.return_value = FakeResponse(200, {"decision": {"decision_id": "d1", "status": "active", "outcome_option_id": None}})
    assert invoke(GetDecisionTool, {"decision_id": "d1"})[0] == ["Decision d1 is active."]
    assert http.call_count == 1


def test_list_rejects_unknown_status_and_edit_needs_a_change(http):
    assert "Unknown status" in invoke(ListDecisionsTool, {"status": "open"})[0][0]
    assert "at least one change" in invoke(EditDecisionTool, {"decision_id": "d1"})[0][0]
    assert "decision's ID" in invoke(GetDecisionTool, {"decision_id": " "})[0][0]
    http.assert_not_called()


# ── error mapping ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("status, body, expected", [
    (401, {"error": "invalid or missing API key", "message": "x"}, "Verdo rejected the API key. Check it in Verdo under Settings > API keys."),
    (404, {"error": "not_found", "message": "Not found."}, "No decision with that ID in this workspace."),
    (429, {"error": "rate", "message": "This workspace has created the most decisions its plan allows today."}, "This workspace has created the most decisions its plan allows today."),
    (429, None, "Verdo's API limit for this workspace was reached. Try again later."),
    (400, {"error": "invalid_arguments", "message": "options must be a list."}, "options must be a list."),
    (403, {"error": "draft_only_key", "message": "This API key is draft-only."}, "This API key is draft-only."),
    (500, None, "Verdo had a problem (HTTP 500). Try again in a few minutes."),
])
def test_errors_become_plain_text(http, status, body, expected):
    http.return_value = FakeResponse(status, body)
    texts, jsons = invoke(GetDecisionTool, {"decision_id": "d1"})
    assert texts == [f"Verdo error: {expected}"]
    assert jsons == []


def test_errors_never_include_the_key(http):
    http.return_value = FakeResponse(400, {"message": f"bad key {KEY}"})
    texts, _ = invoke(GetDecisionTool, {"decision_id": "d1"})
    assert KEY not in texts[0]


def test_network_errors_are_plain_text(http):
    http.side_effect = requests.ConnectionError(f"boom {KEY}")
    texts, _ = invoke(GetDecisionTool, {"decision_id": "d1"})
    assert texts == ["Verdo error: Could not reach Verdo. Check the network and try again."]
    http.side_effect = requests.Timeout()
    assert invoke(GetDecisionTool, {"decision_id": "d1"})[0] == ["Verdo error: Verdo did not answer within 15 seconds. Try again."]


# ── safety line and brand ────────────────────────────────────────────────────

def _tool_yamls():
    provider = yaml.safe_load((ROOT / "provider" / "verdo.yaml").read_text(encoding="utf8"))
    return [yaml.safe_load((ROOT / p).read_text(encoding="utf8")) for p in provider["tools"]]


def test_six_tools_and_none_can_decide():
    tools = _tool_yamls()
    names = sorted(t["identity"]["name"] for t in tools)
    assert names == sorted(["create_decision", "get_decision", "list_decisions", "search_past_decisions", "cancel_decision", "edit_decision"])
    banned = re.compile(r"settle|approve|reject|vote", re.I)
    for t in tools:
        assert not banned.search(t["identity"]["name"]), t["identity"]["name"]
        assert not banned.search(t["extra"]["python"]["source"])
    for src in (ROOT / "tools").glob("*.py"):
        for path in re.findall(r'"(/(?:zapier|v1)/[^"]*)"', src.read_text(encoding="utf8")):
            assert not banned.search(path), (src.name, path)


def test_every_parameter_has_an_english_label_and_a_known_form():
    for t in _tool_yamls():
        for p in t["parameters"]:
            assert p["label"]["en_US"]
            assert p["form"] in ("llm", "form")
            assert p["human_description"]["en_US"]


def _packaged_files():
    skip_dirs = {".venv", ".git", "tests", "__pycache__", ".pytest_cache", ".github"}
    for path in ROOT.rglob("*"):
        if path.is_file() and not (set(path.relative_to(ROOT).parts) & skip_dirs) and path.suffix != ".difypkg":
            yield path


def test_no_packaged_file_mentions_settle():
    hits = [p.name for p in _packaged_files() if "settle" in p.read_text(encoding="utf8", errors="ignore").lower()]
    assert hits == []

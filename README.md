# Verdo

**Author:** aethon-digital
**Version:** 0.0.1
**Type:** tool
**Source repository:** https://github.com/aethon-digital/dify-plugin-verdo

Verdo is the human decision layer for AI agents. Your Dify agent or workflow opens a decision with a question and options; the right people decide in Slack, Microsoft Teams or a browser link; and the agent reads back a recorded outcome.

**Agents propose; people decide.** No tool in this plugin votes, approves, rejects or closes a decision. An agent can open, read, search, correct and cancel decisions, and that is all.

## Setup

1. In Verdo, go to **Settings > API keys** and create a key. The workspace needs an active plan or trial. Keys start with `vdok_`.
2. In Dify, install the Verdo plugin from the Marketplace.
3. Open **Tools > Verdo**, choose **Authorize**, and paste the API key. Dify checks it with a read-only call to Verdo and stores it encrypted.

Optional: to post decisions in Slack, add Verdo's Slack app to the channel and set the **Slack channel ID** on the Create Decision tool (in Slack, open the channel, click its name, and copy the Channel ID at the bottom of the About tab).

## Usage

Add the tools to an Agent app, a Chatflow or a Workflow. A typical agent prompt:

> When I ask to buy something over $500, search past decisions for a precedent, then open a Verdo decision for the ops channel and tell me its link. Check back with get_decision before you place the order.

### Tools

| Tool | What it does |
|---|---|
| **Create Decision** (`create_decision`) | Opens a decision: a question (at most 140 characters) and 2 to 10 options, with an optional deadline in hours (1 to 720, default 48), participants' email addresses, a Slack channel, tags and an idempotency key. Returns the decision's ID and link straight away; it never waits for or makes the decision. Every decision it opens is marked as created by `dify`. |
| **Get Decision** (`get_decision`) | Reads a decision's status, the option people chose with its vote count (e.g. "Decided: Submit this week (1 to 0)") and the vote breakdown. This is how an agent checks back. The JSON field `outcome` is the 30-day outcome review verdict, not the chosen option. |
| **List Decisions** (`list_decisions`) | Lists up to 25 of the workspace's decisions, newest first, filtered by title text, status, tags or creator. |
| **Search Past Decisions** (`search_past_decisions`) | Finds decided decisions on a similar question. A past decision is a record for reference, never approval to act now: every result has `execution_authorized: false`. |
| **Edit Decision** (`edit_decision`) | Changes the question, description or options of a draft or active decision this API key created. A content change clears the votes cast so far. |
| **Cancel Decision** (`cancel_decision`) | Cancels a draft or active decision this API key created. Cancelling decides nothing. |

Options can be given one per line, comma-separated, or as a JSON array. When there are line breaks, each line is one option, so an option such as `Yes, ship it` keeps its comma.

Each tool returns a one-line summary and the full JSON response. Errors come back as plain text, using Verdo's own message where it sends one (for example a lapsed plan or a daily limit), and never include the API key.

If Create Decision reports that a decision **was created, but nobody was notified**, the decision exists in Verdo but the workspace's plan did not allow sending it. Open the link to see why.

## Connection requirements

- Host: the plugin calls only `https://verdo.ink/api` over HTTPS. Allow outbound HTTPS to `verdo.ink` if your Dify instance sits behind a proxy or firewall.
- Authentication: the API key is sent only in the `X-Api-Key` header.
- Timeout: 15 seconds per request.
- The plugin runs no code from users, reads no files and calls no other URLs.

Nothing in the plugin depends on where Dify runs, so Dify Cloud and self-hosted Community Edition behave the same as long as the instance can reach `verdo.ink` over HTTPS.

## Privacy

See [PRIVACY.md](PRIVACY.md). In short: the plugin stores nothing itself. What you send in a tool call (questions, options, email addresses, tags, reasons) goes to Verdo to create or change decisions, under Verdo's privacy policy: https://verdo.ink/privacy

## Support

- Issues: https://github.com/aethon-digital/dify-plugin-verdo/issues
- Email: alex@verdo.ink
- API reference: https://verdo.ink/docs/api

## License

MIT

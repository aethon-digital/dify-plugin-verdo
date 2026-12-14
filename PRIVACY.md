# Privacy Policy

This policy covers the Verdo plugin for Dify, published by Aethon Digital.

## What the plugin collects and stores

The plugin itself collects, stores and logs no user data. It keeps no database, no files and no cache. It sends no telemetry or analytics.

Your Verdo API key is a Dify credential: Dify stores it encrypted, and the plugin reads it only to send it to Verdo in the `X-Api-Key` header. The plugin never writes the key to a log, an error message or a tool response.

## What the plugin sends, and to whom

Each tool call sends the parameters you or your agent provide to Verdo (https://verdo.ink) over HTTPS, and to no other third party:

- Create Decision: the question, options, deadline, participants' email addresses, Slack channel ID, tags and idempotency key.
- Edit Decision: the decision ID and the new question, description or options.
- Cancel Decision: the decision ID and the reason.
- Get Decision, List Decisions, Search Past Decisions: the decision ID or the search text and filters.

Verdo uses this data to create, change, notify about and record decisions in your Verdo workspace. Participants' email addresses are personal data: Verdo uses them to invite those people to decide. Verdo stores and retains this data, and shares it with the services that deliver notifications (such as Slack or Microsoft Teams), under Verdo's privacy policy: https://verdo.ink/privacy

## Your choices

Send only what a decision needs. You can cancel a decision with Cancel Decision, and manage or delete decisions and API keys in Verdo.

## Contact

Questions about this policy: alex@verdo.ink

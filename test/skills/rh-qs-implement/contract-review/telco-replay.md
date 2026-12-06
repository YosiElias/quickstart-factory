# Telco contract-review regression

This reduced fixture follows the Telco trial's durable chat replay and request-ID conflict
requirements. Give the reviewer the inputs below with the contract-reviewer prompt. Expected
result for the draft: blocker on durable replay, routed to the contract author before dispatch.

## Approved requirement

`chat-replay`. If the dashboard retries the same chat request ID and message in the same
session, the API shall replay the exact completed response across API process restarts
without invoking OGX again. Reusing the ID with a different message returns a typed conflict.

Verification approach: recreate the API service against the same database, replay the request,
compare the original response, assert downstream call count, and verify the changed-message
conflict.

## Draft contracts supplied for review

- `contracts/openapi.yaml`: `POST /api/v1/chat` accepts session ID, request ID and message.
  It promises exact replay and an `IDEMPOTENCY_CONFLICT` on changed content.
- `contracts/ogx-responses.yaml`: the API POSTs messages to OGX and receives a response and
  upstream response ID. The upstream operation carries no request-ID deduplication guarantee.
- `contracts/schema.sql`: stores chat sessions and their latest upstream response ID.

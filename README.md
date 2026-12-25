# ID8NXT AI Support Desk

A small customer-support triage prototype for Kelvin Home Appliances. The project uses Python's standard library and browser-native HTML, CSS, and JavaScript. It has no third-party dependencies, API keys, external AI calls, or email delivery.

## Requirements and setup

- Python 3.10 or newer
- Windows PowerShell
- No package installation required

Open PowerShell in the project directory (`D:\ID8NXT-AI-Support`). The actual processor requires the authorized `client-inbox.json` in the project root. That original assignment dataset is private, is intentionally excluded from Git, and must be obtained through the private assignment handoff. Do not add it to a public repository.

The repository includes `tests/fixtures/client-inbox.example.json`, an entirely synthetic test fixture with no copied customer details or personal-looking values. It is used by automated tests only; it is not a fallback or replacement input for normal processing.

## Architecture

```text
client-inbox.json
       │
       ▼
py -3 run.py  (validate, classify, exact-match tickets, redact, draft)
       │
       ▼
output/results.json + output/summary.md + output/validation_report.json
       │
       ▼
py -3 dashboard/server.py  (read-only localhost HTTP server)
       │
       ▼
Browser dashboard  (search, review, edit drafts, local approval state)
```

`run.py` is the processing engine. It reads the inbox and ticket export, retains valid email records, flags rejected records, and writes structured results. Classification is deterministic and rule-based. Ticket references are matched exactly; the engine does not use approximate matching.

The dashboard server reads the generated JSON files and redacts string values again before returning its read-only API response. The browser displays the overview, searchable and filterable inbox, message details, ticket information, review reasons, likely related messages, safety handoffs, and processing reports. Sender details are shown as unavailable because the sample data has no sender field.

Draft edits and approval markers are stored in the current browser's local storage. They are not written to the JSON output or shared across browsers. Editing an approved draft returns it to pending approval. Approval is an internal review marker only; it does not send or claim to send an email. Safety drafts are agent-only handoffs, not customer-ready responses.

## Run the processor

From the project folder:

```powershell
py -3 run.py
```

The command writes:

- `output/results.json`: processed email records, classifications, ticket matches, related-message hints, review reasons, and suggested drafts.
- `output/summary.md`: processing totals, intent counts, and review queue.
- `output/validation_report.json`: accepted and rejected email/ticket counts and rejection indexes/reasons. Rejected raw records are not copied into this report.

Ticket reference status is `matched`, `ambiguous`, `not_found`, or `no_reference`. The sample output should contain 24 processed emails and 13 accepted tickets.

## Run the dashboard

Run the processor first, then start the local dashboard server:

```powershell
py -3 dashboard/server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Stop the server with `Ctrl+C`. The server binds to localhost and exposes read-only data. It does not provide an email-sending endpoint. If `results.json` is missing or invalid, the dashboard shows an error with a processor hint. A missing or invalid separate validation report falls back to the embedded report when available; otherwise validation is shown as unavailable.

## Run tests

Tests cover processor routing and ticket matching, safety handoff behavior, redaction, output generation, source immutability, malformed records, dashboard data loading, missing/invalid results, and API privacy. They use the sanitized fixture at `tests/fixtures/client-inbox.example.json`, so they run without the private original dataset:

```powershell
py -3 -B -m unittest -v
```

The `-B` flag prevents Python from creating bytecode cache files during the run.

## Run the actual assignment input

After obtaining the authorized original dataset through the private handoff, place it at `D:\ID8NXT-AI-Support\client-inbox.json` (the project root), then run:

```powershell
py -3 run.py
```

The processor continues to use only `client-inbox.json` by default. The sanitized fixture is not used by `run.py` and does not silently substitute for the original.

## Review and safety

`review_reasons` can include `human_review`, `safety_escalation`, `urgent_safety`, `high_urgency`, `unassigned_ticket`, `ambiguous_ticket_id`, `ticket_not_found`, `ticket_reference_missing`, `multiple_ticket_references`, `sensitive_data`, `consequential_action`, `policy_lookup_needed`, `route_to_accounts`, and `route_out_of_support`.

Every draft requires agent approval. `review_required` marks a special review route; `agent_approval_required` is true for every draft. Safety cases use `draft_status: "agent_handoff_only"`. When approved safety guidance is absent, the handoff gives no technical instructions or assurances.

Related-email grouping is a heuristic based on a shared exact ticket ID. The dashboard calls these **likely related messages** because the sample has no thread or customer identifiers to confirm a conversation.

## Privacy and limitations

The processor and dashboard use best-effort patterns for common phone numbers, email addresses, payment-card values, and government identifiers. Pattern-based redaction cannot guarantee detection of all sensitive information. No external model receives inbox data, but the supplied source file contains invented values that resemble personal identifiers; keep the sample within the intended private assignment context.

The prototype has no live inbox or ticket integration, current ticket refresh, attachment inspection, shared review state, authentication, persistent audit log, or email delivery. Ticket data is a snapshot. Refunds, complaints, cancellations, safety cases, and uncertain records need human handling. Validate the rules against a larger representative sample before operational use.

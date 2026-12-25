# ID8NXT AI Support Desk

A customer-support triage and email-assistance prototype built for **Kelvin Home Appliances**. The project processes customer emails, identifies intent and urgency, matches service tickets, detects potential safety issues, redacts common sensitive information, and prepares response drafts for human review.

Built using Python's standard library and browser-native HTML, CSS, and JavaScript. No third-party dependencies, external AI APIs, or automatic email delivery are used.

## Project Overview

The ID8NXT AI Support Desk demonstrates how customer-support workflows can be organized and assisted through structured processing and a local dashboard.

The system helps support agents:
- Review incoming customer emails.
- Identify email intent and urgency.
- Match exact service-ticket references.
- Detect potentially related messages.
- Identify cases requiring human review.
- Flag safety-related cases for agent handoff.
- Redact common sensitive information.
- Prepare suggested responses for agent approval.

## Dashboard Screenshots

### 1. Dashboard Overview
![Dashboard Overview](screenshots/Screenshot%202026-12-25%20181551.png)

### 2. Customer Inbox
![Customer Inbox](screenshots/Screenshot%202026-12-25%20181600.png)

### 3. Safety Review Queue
![Safety Review Queue](screenshots/Screenshot%202026-12-25%20181611.png)

### 4. Processing Reports
![Processing Reports](screenshots/Screenshot%202026-12-25%20181618.png)

## Key Features

### Email Processing
- Processes customer email records from JSON.
- Validates individual email and ticket records.
- Classifies customer intent and urgency using deterministic rules.
- Generates structured processing results.

### Service Ticket Matching
- Uses exact ticket-reference matching.
- Identifies matched, ambiguous, missing, and absent ticket references.
- Flags unassigned tickets for human review.

### Safety and Human Review
- Flags potentially safety-related cases.
- Supports agent-only safety handoffs.
- Requires agent approval for every response draft.
- Does not automatically send emails or provide unapproved safety instructions.

### Sensitive Information Handling
- Uses pattern-based redaction for common phone numbers, email addresses, payment-card values, and government identifiers.
- Applies additional redaction when dashboard API responses are generated.

### Interactive Dashboard
- Searchable and filterable customer inbox.
- Email details and ticket information.
- Review reasons and likely related-message groups.
- Dedicated safety handoff queue.
- Processing reports and validation information.
- Browser-local draft editing and approval markers.

## Technology Stack

| Component | Technology |
|---|---|
| Processing engine | Python 3 |
| Data format | JSON |
| Dashboard structure | HTML |
| Dashboard styling | CSS |
| Dashboard interactions | JavaScript |
| Local server | Python standard library HTTP server |
| Automated testing | Python unittest |
| Version control | Git and GitHub |

No external packages or API keys are required.

## Architecture

```text
             PRIVATE ASSIGNMENT INPUT
                 client-inbox.json
                        |
                        v
                Python Processing
                     run.py
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      Validate      Classify      Match Tickets
          |             |             |
          +-------------+-------------+
                        |
                        v
                 Redact and Draft
                        |
                        v
                Generated Outputs
          +-------------+-------------+
          |             |             |
          v             v             v
       results.json  summary.md  validation_report.json
          |
          v
       Dashboard Server
    dashboard/server.py
          |
          v
     Browser Dashboard
          |
          v
   Search / Review / Edit Drafts
          |
          v
     Local Approval State
```

### Project Structure

```text
ID8NXT-AI-Support/
|
+-- dashboard/
|   +-- server.py
|   +-- index.html
|   +-- styles.css
|   +-- app.js
|   +-- test_server.py
|
+-- output/
|   +-- results.json
|   +-- summary.md
|   +-- validation_report.json
|
+-- screenshots/
|
+-- tests/
|   +-- fixtures/
|       +-- client-inbox.example.json
|
+-- run.py
+-- test_run.py
+-- README.md
+-- client-note.md
+-- .gitignore
```

## Requirements and Setup

- Python 3.10 or newer.
- Windows PowerShell.
- Git (optional, for repository management).
- No package installation required.

Open PowerShell in the project directory:

```powershell
cd D:\ID8NXT-AI-Support
```

The actual processor requires the authorized `client-inbox.json` file in the project root. The original assignment dataset is private and intentionally excluded from Git. Obtain it through the private assignment handoff. Do not add it to a public repository.

The repository includes `tests/fixtures/client-inbox.example.json`, an entirely synthetic test fixture. It contains no copied customer details or personal-looking values. It is used by automated tests only and is not a replacement for the original assignment input.

## Run the Processor

From the project folder:

```powershell
py -3 run.py
```

The command generates:

| File | Purpose |
|---|---|
| `output/results.json` | Processed emails, classifications, ticket matches, related-message hints, review reasons, and suggested drafts. |
| `output/summary.md` | Processing totals, intent counts, and review queue. |
| `output/validation_report.json` | Accepted and rejected email/ticket counts and rejection indexes/reasons. |

Rejected raw records are not copied into the validation report.

Ticket reference status can be:
- `matched`
- `ambiguous`
- `not_found`
- `no_reference`

The original sample output contains 24 processed emails and 13 accepted tickets.

## Run the Dashboard

Run the processor first, then start the local dashboard server:

```powershell
py -3 dashboard/server.py
```

Open the dashboard in your browser:

[http://127.0.0.1:8765](http://127.0.0.1:8765)

Stop the server using `Ctrl+C`.

The server binds to localhost and exposes read-only data. It does not provide an email-sending endpoint.

If `results.json` is missing or invalid, the dashboard displays an error with a processor hint. If the separate validation report is missing or invalid, the dashboard uses the embedded report when available; otherwise validation is shown as unavailable.

## Run Automated Tests

The automated tests cover:
- Processor routing and ticket matching.
- Safety handoff behavior.
- Sensitive-data redaction.
- Output generation.
- Source-file immutability.
- Malformed records.
- Dashboard data loading.
- Missing and invalid results.
- API privacy behavior.

Tests use the sanitized fixture at `tests/fixtures/client-inbox.example.json`, so they can run without the private original assignment dataset.

```powershell
py -3 -B -m unittest -v
```

The `-B` flag prevents Python from creating bytecode cache files during the test run.

## Run the Actual Assignment Input

After obtaining the authorized original dataset through the private handoff, place it here:

```text
D:\ID8NXT-AI-Support\client-inbox.json
```

Then execute:

```powershell
py -3 run.py
```

The processor uses only `client-inbox.json` by default. The sanitized fixture is not used by `run.py` and does not silently replace the original input.

## Review and Safety

Possible `review_reasons` include:

- `human_review`
- `safety_escalation`
- `urgent_safety`
- `high_urgency`
- `unassigned_ticket`
- `ambiguous_ticket_id`
- `ticket_not_found`
- `ticket_reference_missing`
- `multiple_ticket_references`
- `sensitive_data`
- `consequential_action`
- `policy_lookup_needed`
- `route_to_accounts`
- `route_out_of_support`

Every draft requires agent approval. `review_required` marks a special review route, while `agent_approval_required` is true for every draft.

Safety cases use:

```text
draft_status: "agent_handoff_only"
```

When approved safety guidance is absent, the handoff provides no technical instructions or assurances.

Related-email grouping is a heuristic based on a shared exact ticket ID. These are described as **likely related messages**, because the sample does not contain thread or customer identifiers to confirm a conversation.

## Privacy and Limitations

The processor and dashboard use best-effort patterns to identify common phone numbers, email addresses, payment-card values, and government identifiers. Pattern-based redaction cannot guarantee detection of every sensitive value.

Important limitations:

- Classification and urgency detection are deterministic and rule-based, not powered by an AI model.
- Redaction is pattern-based and cannot guarantee complete protection.
- Draft edits and approval markers are stored in the current browser's local storage.
- Approval is an internal review marker only; no email is sent.
- Ticket data is a snapshot and is not refreshed from a live service system.
- Related-message grouping is heuristic.
- No live inbox or ticket integration is included.
- No attachment inspection, authentication, shared review state, or persistent audit log is implemented.
- Refunds, complaints, cancellations, safety cases, and uncertain records require human handling.

The prototype is intended for demonstration and evaluation. Validate its rules against a larger representative dataset before operational use.

## Project Status

**Prototype completed:** processing engine, local dashboard, safety routing, sanitized automated tests, and GitHub documentation.

This project demonstrates a structured customer-support workflow with human oversight and privacy-conscious handling. It does not claim autonomous AI decision-making or automated customer communication.
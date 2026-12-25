# Inbox processing summary

Processed **24 of 24** valid emails.
Rejected **0** email records and **0** ticket records; see `validation_report.json`.

Every draft requires agent approval. Safety items are agent-only handoffs and must not be sent as written.
Related email groups are likely related messages based on a shared exact ticket ID; no thread or customer IDs are present.

## Intent counts

- cancellation_request: 1
- document_or_sensitive_case: 1
- installation_question: 1
- refund_request: 2
- safety_issue: 1
- sales_or_partnership: 1
- service_complaint: 3
- service_status: 13
- vendor_payment: 1

## Review queue

| Email | Intent | Urgency | Ticket reference status | Ticket match | Likely related messages | Review reasons |
|---|---|---|---|---|---|---|
| m01 | service_status | high | matched | SR-40112 | m07, m15 | high_urgency, human_review |
| m02 | refund_request | normal | no_reference | none | none | human_review |
| m03 | service_complaint | high | matched | SR-39877 | none | high_urgency, human_review, sensitive_data |
| m04 | service_status | normal | matched | SR-40130 | none | human_review, unassigned_ticket |
| m05 | service_status | normal | matched | SR-40087 | none | none |
| m06 | vendor_payment | normal | no_reference | none | none | route_to_accounts |
| m07 | service_status | high | matched | SR-40112 | m01, m15 | high_urgency, human_review |
| m08 | document_or_sensitive_case | high | matched | SR-40141 | none | high_urgency, human_review, sensitive_data |
| m09 | service_status | normal | matched | SR-40155 | none | none |
| m10 | service_status | normal | matched | SR-40102 | none | none |
| m11 | safety_issue | urgent | no_reference | none | none | human_review, safety_escalation, urgent_safety |
| m12 | service_status | normal | matched | SR-40099 | m22 | none |
| m13 | cancellation_request | normal | matched | SR-40126 | none | consequential_action, human_review |
| m14 | service_status | normal | ambiguous | none | none | ambiguous_ticket_id, human_review |
| m15 | service_complaint | high | matched | SR-40112 | m01, m07 | high_urgency, human_review |
| m16 | sales_or_partnership | low | no_reference | none | none | route_out_of_support |
| m17 | service_status | normal | matched | SR-40144 | none | none |
| m18 | refund_request | normal | no_reference | none | none | human_review |
| m19 | service_status | normal | matched | SR-40118 | none | none |
| m20 | service_complaint | high | matched | SR-40093 | none | high_urgency, human_review |
| m21 | service_status | normal | not_found | none | none | human_review, ticket_not_found |
| m22 | service_status | normal | matched | SR-40099 | m12 | none |
| m23 | installation_question | normal | no_reference | none | none | human_review, policy_lookup_needed |
| m24 | service_status | normal | matched | SR-40133 | none | none |

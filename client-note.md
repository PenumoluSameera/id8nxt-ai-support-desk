# Note for Kelvin Home Appliances

We built a Python standard-library email-processing engine for the supplied inbox and service-ticket export. It validates individual records, assigns rule-based intent and urgency labels, matches exact ticket IDs, applies best-effort redaction, and creates structured results and suggested replies. The sample run processed all 24 emails and accepted all 13 ticket records.

We also built a local dark-mode dashboard for the operations team. It provides an overview, searchable and filterable inbox, email and ticket details, a separate safety queue, likely related-message links, and processing and validation reports. Sender details are marked unavailable because they were not included in the sample.

Agents can edit drafts and record an approval status in their browser. Those changes stay in that browser and are not written back to the processing output. Approval is an internal review marker only; **it does not send an email**. Safety cases appear as agent-only handoffs when approved product guidance is not present.

This is a review prototype, not an autonomous support system. Classification uses deterministic rules rather than an AI model. Redaction is pattern-based and cannot guarantee detection of every sensitive value. Ticket data may be stale, and the prototype cannot inspect attachments, confirm live appointments, process refunds or cancellations, or share review state between agents.

Next, we recommend validating the routing and redaction against a larger representative sample, connecting to approved inbox and ticket-system interfaces for current read-only data, and adding access controls and an auditable shared review workflow. A pilot should keep agents in control and measure accuracy and handling time before considering any narrowly scoped automation. We would not recommend automatically replying to every email or sending raw personal information to a model.

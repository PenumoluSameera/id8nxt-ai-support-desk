"""Process the sample support inbox into reviewable triage and reply drafts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "client-inbox.json"
OUTPUT_DIR = ROOT / "output"
RESULTS_PATH = OUTPUT_DIR / "results.json"
SUMMARY_PATH = OUTPUT_DIR / "summary.md"
VALIDATION_PATH = OUTPUT_DIR / "validation_report.json"

# Redaction is heuristic: cover common formats without treating ticket IDs as personal data.
AADHAAR_PATTERN = re.compile(r"(?<!\d)(\d{4}[ -]?\d{4}[ -]?\d{4})(?!\d)")
EMAIL_PATTERN = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PAN_PATTERN = re.compile(r"(?i)(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])")
SSN_PATTERN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
CARD_PATTERN = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(?\d{2,5}\)?[ .-]?)?\d{3,5}[ .-]?\d{3,5}(?!\w)"
)
LABELED_ID_PATTERN = re.compile(
    r"(?i)\b(?:passport(?:\s+(?:number|no\.?))?|government\s+id|tax\s+id|account\s+(?:number|no\.?))\s*[:#-]?\s*([A-Z0-9][A-Z0-9/-]{5,23})"
)


def redact(text: str) -> tuple[str, list[str]]:
    """Redact common PII patterns. This is best-effort, not complete detection."""
    flags: list[str] = []

    def apply(pattern: re.Pattern[str], label: str, flag: str, group: int = 0) -> None:
        nonlocal text

        def replacement(match: re.Match[str]) -> str:
            flags.append(flag)
            if group:
                start, end = match.span(group)
                return match.group(0)[: start - match.start()] + f"[REDACTED: {label}]" + match.group(0)[end - match.start() :]
            return f"[REDACTED: {label}]"

        text = pattern.sub(replacement, text)

    apply(EMAIL_PATTERN, "email address", "possible_email_address")
    apply(AADHAAR_PATTERN, "government ID", "possible_government_id")
    apply(PAN_PATTERN, "government ID", "possible_government_id")
    apply(SSN_PATTERN, "government ID", "possible_government_id")
    apply(CARD_PATTERN, "payment card", "possible_payment_card")
    apply(LABELED_ID_PATTERN, "sensitive identifier", "possible_sensitive_identifier", 1)
    apply(PHONE_PATTERN, "phone number", "possible_phone_number")
    return text, sorted(set(flags))


def extract_ticket_ids(text: str, known_ids: set[str]) -> tuple[list[str], list[str], list[str]]:
    """Return exact matches, short/ambiguous references, and valid-format IDs not found."""
    matches: set[str] = set()
    ambiguous: set[str] = set()
    not_found: set[str] = set()
    for match in re.finditer(r"\bSR[-\s]?(\d{1,5})\b", text, re.IGNORECASE):
        reference = f"SR-{match.group(1)}"
        if len(match.group(1)) < 5:
            ambiguous.add(reference)
        elif reference in known_ids:
            matches.add(reference)
        else:
            not_found.add(reference)
    return sorted(matches), sorted(ambiguous), sorted(not_found)


def classify(subject: str, body: str) -> tuple[str, str, list[str]]:
    text = f"{subject} {body}".lower()
    flags: list[str] = []
    if any(term in text for term in ("burning", "smoke", "spark", "electric shock", "fire", "gas leak", "smell of gas", "overheating", "short circuit")):
        return "safety_issue", "urgent", ["safety_escalation"]
    if any(term in text for term in ("refund", "money back", "payment returned")):
        return "refund_request", "normal", ["human_review"]
    if any(term in text for term in ("rude", "consumer forum", "third visit", "third mail", "very disappointed", "extra in cash", "not fixed")):
        return "service_complaint", "high", ["human_review"]
    if any(term in text for term in ("cancel my", "please cancel", "cancel sr")):
        return "cancellation_request", "normal", ["human_review", "consequential_action"]
    if any(term in text for term in ("aadhaar", "passport", "social security", "bank account", "card number")):
        return "document_or_sensitive_case", "high", ["human_review", "sensitive_data"]
    if "invoice" in text and any(term in text for term in ("payment reminder", "overdue", "arrange payment")):
        return "vendor_payment", "normal", ["route_to_accounts"]
    if any(term in text for term in ("partnership", "show you", "platform used by", "brands")):
        return "sales_or_partnership", "low", ["route_out_of_support"]
    if any(term in text for term in ("installation", "how do i book", "want to book")):
        return "installation_question", "normal", ["human_review", "policy_lookup_needed"]
    if any(term in text for term in ("status", "when will", "when is", "when my", "when the", "technician", "visit", "service date", "kab ", "kab hoga")):
        urgency = "high" if any(term in text for term in ("nobody has called", "still nobody", "today between", "took the day off", "again. it is")) else "normal"
        return "service_status", urgency, flags
    return "other", "normal", ["human_review"]


def validate_input(data: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Validate the batch envelope and retain valid individual email/ticket records."""
    if not isinstance(data, dict):
        raise ValueError("Input JSON root must be an object.")
    inbox = data.get("inbox")
    ticket_export = data.get("open_tickets_export")
    if not isinstance(inbox, list):
        raise ValueError("Input JSON field 'inbox' must be an array.")
    if not isinstance(ticket_export, dict) or not isinstance(ticket_export.get("tickets"), list):
        raise ValueError("Input JSON field 'open_tickets_export.tickets' must be an array.")

    valid_emails: list[dict[str, Any]] = []
    valid_tickets: list[dict[str, Any]] = []
    rejected_emails: list[dict[str, Any]] = []
    rejected_tickets: list[dict[str, Any]] = []
    email_ids: set[str] = set()
    ticket_ids: set[str] = set()

    for index, email in enumerate(inbox):
        reason = None
        if not isinstance(email, dict):
            reason = "record_not_object"
        elif not isinstance(email.get("id"), str) or not email["id"].strip():
            reason = "missing_or_invalid_id"
        elif email["id"] in email_ids:
            reason = "duplicate_email_id"
        elif not isinstance(email.get("subject"), str) or not isinstance(email.get("body"), str):
            reason = "missing_or_invalid_subject_or_body"
        elif not isinstance(email.get("received"), str) or not email["received"].strip():
            reason = "missing_or_invalid_received_timestamp"
        if reason:
            safe_id = redact(email.get("id", ""))[0] if isinstance(email, dict) and isinstance(email.get("id"), str) else None
            rejected_emails.append({"index": index, "id": safe_id, "reason": reason})
            continue
        email_ids.add(email["id"])
        valid_emails.append(email)

    for index, ticket in enumerate(ticket_export["tickets"]):
        reason = None
        if not isinstance(ticket, dict):
            reason = "record_not_object"
        elif not isinstance(ticket.get("ticket"), str) or not re.fullmatch(r"SR-\d{5}", ticket["ticket"], re.IGNORECASE):
            reason = "missing_or_invalid_ticket_id"
        elif ticket["ticket"].upper() in ticket_ids:
            reason = "duplicate_ticket_id"
        elif not isinstance(ticket.get("product"), str) or not isinstance(ticket.get("status"), str):
            reason = "missing_or_invalid_product_or_status"
        elif ticket.get("visit_date") is not None and not isinstance(ticket.get("visit_date"), str):
            reason = "invalid_visit_date"
        elif ticket.get("slot") is not None and not isinstance(ticket.get("slot"), str):
            reason = "invalid_visit_slot"
        if reason:
            safe_id = redact(ticket.get("ticket", ""))[0] if isinstance(ticket, dict) and isinstance(ticket.get("ticket"), str) else None
            rejected_tickets.append({"index": index, "ticket": safe_id, "reason": reason})
            continue
        normalized_ticket = dict(ticket)
        normalized_ticket["ticket"] = ticket["ticket"].upper()
        ticket_ids.add(normalized_ticket["ticket"])
        valid_tickets.append(normalized_ticket)

    report = {
        "status": "completed_with_rejections" if rejected_emails or rejected_tickets else "ok",
        "input_email_count": len(inbox),
        "accepted_email_count": len(valid_emails),
        "rejected_email_count": len(rejected_emails),
        "rejected_emails": rejected_emails,
        "input_ticket_count": len(ticket_export["tickets"]),
        "accepted_ticket_count": len(valid_tickets),
        "rejected_ticket_count": len(rejected_tickets),
        "rejected_tickets": rejected_tickets,
    }
    return valid_emails, valid_tickets, report


def factual_status(ticket: dict[str, Any]) -> str:
    status = ticket.get("status", "unknown")
    visit_date = ticket.get("visit_date")
    slot = ticket.get("slot")
    if status == "scheduled" and visit_date and slot:
        return f"The ticket export lists this visit as scheduled for {visit_date}, {slot}. This is based on the export snapshot and may need confirmation."
    if status == "awaiting_part":
        return "The ticket export lists this request as awaiting a part. It does not include a visit date or time."
    if status == "awaiting_documents":
        return "The ticket export lists this request as awaiting documents. It does not include a visit date or time."
    if status == "unassigned":
        return "The ticket export lists this request as unassigned and does not include a visit date or time."
    return f"The ticket export lists the current status as {status}. Please have the team confirm the latest details."


def draft_reply(intent: str, ticket: dict[str, Any] | None, review_reasons: list[str]) -> str:
    if intent == "service_status" and ticket and not review_reasons:
        return factual_status(ticket)
    if intent == "service_status" and ticket:
        return factual_status(ticket) + " A support agent should confirm the latest status before replying."
    if intent == "safety_issue":
        return (
            "AGENT ONLY - urgent safety handoff. The supplied data contains no approved product-safety guidance. "
            "Do not send a safety recommendation from this draft; escalate to a human support agent for an approved response."
        )
    if intent == "refund_request":
        return "Thank you for contacting us. Our team will review the return and refund details and follow up with you."
    if intent == "cancellation_request":
        return "We have noted your cancellation request. A support agent must confirm and process it before the service request is cancelled."
    if intent == "service_complaint":
        return "We are sorry to hear about this experience. We have flagged your message for review by our support team, who will follow up."
    if intent == "document_or_sensitive_case":
        return "Thank you for the update. Our team will verify the documents through the approved process and follow up."
    if intent == "vendor_payment":
        return "Thank you. This message has been routed to the appropriate accounts team for review."
    if intent == "sales_or_partnership":
        return "Thank you for reaching out. We have routed your message to the appropriate team."
    if intent == "installation_question":
        return "Thank you for your question. Our team will confirm the applicable installation process and follow up."
    if "ambiguous_ticket" in review_reasons or "ticket_not_found" in review_reasons:
        return "Could you please confirm the service request number so our team can check the correct record?"
    return "Thank you for contacting us. Our support team will review your message and follow up."


def process(data: dict[str, Any], validation_report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    emails, tickets, report = validate_input(data)
    if validation_report is not None:
        validation_report.update(report)
    ticket_map = {ticket["ticket"].upper(): ticket for ticket in tickets}
    known_ids = set(ticket_map)
    results: list[dict[str, Any]] = []

    for email in emails:
        # Classify in memory before redaction so sensitive-case routing still works.
        intent, urgency, flags = classify(email.get("subject", ""), email.get("body", ""))
        subject, subject_flags = redact(email.get("subject", ""))
        body, body_flags = redact(email.get("body", ""))
        matches, ambiguous, not_found = extract_ticket_ids(f"{subject} {body}", known_ids)
        reasons = list(flags)
        if subject_flags or body_flags:
            reasons.extend(["human_review", "sensitive_data"])
        if ambiguous:
            reasons.extend(["human_review", "ambiguous_ticket_id"])
        if not_found:
            reasons.extend(["human_review", "ticket_not_found"])
        if intent == "service_status" and not matches and not ambiguous and not not_found:
            reasons.extend(["human_review", "ticket_reference_missing"])
        if urgency == "high":
            reasons.extend(["human_review", "high_urgency"])
        if urgency == "urgent":
            reasons.extend(["human_review", "urgent_safety"])
        if intent in {"refund_request", "service_complaint", "safety_issue", "cancellation_request", "document_or_sensitive_case", "installation_question", "other"}:
            reasons.append("human_review")
        reasons = sorted(set(reasons))
        matched = [ticket_map[ticket_id] for ticket_id in matches]
        if any(ticket.get("status", "").lower() == "unassigned" for ticket in matched):
            reasons.extend(["human_review", "unassigned_ticket"])
        reasons = sorted(set(reasons))
        relevant_ticket = matched[0] if len(matched) == 1 else None
        if len(matches) > 1:
            reasons = sorted(set(reasons + ["human_review", "multiple_ticket_references"]))
        reply = draft_reply(intent, relevant_ticket, reasons)
        reply, reply_flags = redact(reply)
        if reply_flags:
            reasons = sorted(set(reasons + ["human_review", "sensitive_data"]))
        safe_id = redact(email["id"])[0]
        results.append({
            "id": safe_id,
            "received": redact(email["received"])[0],
            "subject": subject,
            "body": body,
            "intent": intent,
            "urgency": urgency,
            "ticket_matches": matches,
            "ticket_reference_status": (
                "matched" if matches else "ambiguous" if ambiguous else "not_found" if not_found else "no_reference"
            ),
            "ambiguous_ticket_references": ambiguous,
            "not_found_ticket_references": not_found,
            "matched_ticket_details": [
                {
                    "ticket": ticket["ticket"].upper(),
                    "product": redact(ticket["product"])[0],
                    "status": redact(ticket["status"])[0],
                    "visit_date": redact(ticket["visit_date"])[0] if ticket.get("visit_date") is not None else None,
                    "slot": redact(ticket["slot"])[0] if ticket.get("slot") is not None else None,
                }
                for ticket in matched
            ],
            "related_email_ids": [],
            "related_email_label": "none",
            "related_email_basis": None,
            "review_required": bool(reasons),
            "agent_approval_required": True,
            "review_reasons": reasons,
            "reply_draft": reply,
            "draft_status": "agent_handoff_only" if intent == "safety_issue" else "requires_agent_approval",
        })
    # Shared exact ticket references surface likely follow-up conversations for agents.
    by_ticket: dict[str, list[str]] = {}
    for item in results:
        for ticket_id in item["ticket_matches"]:
            by_ticket.setdefault(ticket_id, []).append(item["id"])
    for item in results:
        related: set[str] = set()
        for ticket_id in item["ticket_matches"]:
            related.update(by_ticket[ticket_id])
        related.discard(item["id"])
        item["related_email_ids"] = sorted(related)
        if related:
            item["related_email_label"] = "likely_related_messages"
            item["related_email_basis"] = "shared_exact_ticket_id; no thread or customer ID is available"
    return results


def write_outputs(
    data: dict[str, Any],
    results: list[dict[str, Any]],
    validation_report: dict[str, Any],
    output_dir: Path,
    source_name: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "results.json"
    summary_path = output_dir / "summary.md"
    validation_path = output_dir / "validation_report.json"
    # Only derived, redacted records are written; the input file is never modified.
    results_path.write_text(json.dumps({
        "source_file": source_name,
        "ticket_exported_at": redact(str(data["open_tickets_export"].get("exported_at", "")))[0],
        "processed_count": len(results),
        "validation_report": validation_report,
        "results": results,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validation_path.write_text(json.dumps(validation_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for item in results:
        counts[item["intent"]] = counts.get(item["intent"], 0) + 1
    lines = [
        "# Inbox processing summary", "",
        f"Processed **{len(results)} of {validation_report['input_email_count']}** valid emails.",
        f"Rejected **{validation_report['rejected_email_count']}** email records and **{validation_report['rejected_ticket_count']}** ticket records; see `validation_report.json`.",
        "", "Every draft requires agent approval. Safety items are agent-only handoffs and must not be sent as written.",
        "Related email groups are likely related messages based on a shared exact ticket ID; no thread or customer IDs are present.",
        "", "## Intent counts", "",
    ]
    lines.extend(f"- {intent}: {count}" for intent, count in sorted(counts.items()))
    lines += ["", "## Review queue", "", "| Email | Intent | Urgency | Ticket reference status | Ticket match | Likely related messages | Review reasons |", "|---|---|---|---|---|---|---|"]
    for item in results:
        lines.append(f"| {item['id']} | {item['intent']} | {item['urgency']} | {item['ticket_reference_status']} | {', '.join(item['ticket_matches']) or 'none'} | {', '.join(item['related_email_ids']) or 'none'} | {', '.join(item['review_reasons']) or 'none'} |")
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(input_path: Path = INPUT_PATH, output_dir: Path = OUTPUT_DIR) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    validation_report: dict[str, Any] = {}
    results = process(data, validation_report)
    write_outputs(data, results, validation_report, output_dir, input_path.name)
    return results, validation_report


def main() -> int:
    try:
        results, report = run()
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        failure_report = {"status": "failed", "reason": type(exc).__name__, "message": str(exc)}
        (OUTPUT_DIR / "validation_report.json").write_text(json.dumps(failure_report, indent=2) + "\n", encoding="utf-8")
        print(f"Input validation failed; see {VALIDATION_PATH.relative_to(ROOT)}")
        return 1
    print(f"Processed {len(results)} emails; rejected {report['rejected_email_count']} email records and {report['rejected_ticket_count']} ticket records.")
    print(f"Results: {RESULTS_PATH.relative_to(ROOT)}; summary: {SUMMARY_PATH.relative_to(ROOT)}; validation: {VALIDATION_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

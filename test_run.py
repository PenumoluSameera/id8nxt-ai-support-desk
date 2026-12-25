import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from run import extract_ticket_ids, process, redact, run as run_app

FIXTURE_PATH = Path(__file__).resolve().parent / "tests" / "fixtures" / "client-inbox.example.json"


class InboxProcessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_path = FIXTURE_PATH
        cls.source_bytes = cls.fixture_path.read_bytes()
        cls.data = json.loads(cls.source_bytes.decode("utf-8"))
        cls.results = process(cls.data)
        cls.by_id = {item["id"]: item for item in cls.results}

    def test_routing_for_unassigned_and_high_urgency_messages(self):
        self.assertIn("unassigned_ticket", self.by_id["m07"]["review_reasons"])
        for email_id in ("m03", "m07"):
            self.assertEqual(self.by_id[email_id]["urgency"], "high")
            self.assertIn("high_urgency", self.by_id[email_id]["review_reasons"])

    def test_ambiguous_and_missing_ticket_ids_are_distinct(self):
        short = self.by_id["m05"]
        self.assertEqual(short["ticket_reference_status"], "ambiguous")
        self.assertEqual(short["ambiguous_ticket_references"], ["SR-7001"])
        self.assertIn("ambiguous_ticket_id", short["review_reasons"])
        absent = self.by_id["m06"]
        self.assertEqual(absent["ticket_reference_status"], "not_found")
        self.assertEqual(absent["not_found_ticket_references"], ["SR-79999"])
        self.assertIn("ticket_not_found", absent["review_reasons"])
        self.assertNotIn("ambiguous_ticket_id", absent["review_reasons"])
        self.assertEqual(extract_ticket_ids("SR-7001", {"SR-70001"}), ([], ["SR-7001"], []))

    def test_safety_case_is_an_agent_only_handoff(self):
        safety = self.by_id["m04"]
        self.assertEqual(safety["intent"], "safety_issue")
        self.assertEqual(safety["urgency"], "urgent")
        self.assertTrue(safety["agent_approval_required"])
        self.assertEqual(safety["draft_status"], "agent_handoff_only")
        self.assertIn("safety_escalation", safety["review_reasons"])
        self.assertIn("AGENT ONLY", safety["reply_draft"])
        self.assertIn("no approved product-safety guidance", safety["reply_draft"])
        self.assertNotIn("manufacturer", safety["reply_draft"].lower())

    def test_shared_ticket_groups_are_labeled_likely_related(self):
        expected_groups = (("m01", "m02"), ("m07", "m08"))
        for group in expected_groups:
            for email_id in group:
                expected_related = sorted(set(group) - {email_id})
                self.assertEqual(self.by_id[email_id]["related_email_ids"], expected_related)
                self.assertEqual(self.by_id[email_id]["related_email_label"], "likely_related_messages")
                self.assertIn("no thread or customer ID", self.by_id[email_id]["related_email_basis"])

    def test_generated_outputs_redact_detected_sensitive_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            output_dir = temp_path / "output"
            synthetic_data = copy.deepcopy(self.data)
            synthetic_data["inbox"].append({
                "id": "m10",
                "received": "2026-01-15T10:15:00+00:00",
                "subject": "Synthetic privacy pattern check",
                "body": "Contact example.person@example.test, call +1 415 555 0132, sample government ID 1111 2222 3333.",
            })
            source_path = temp_path / "synthetic-input.json"
            source_path.write_text(json.dumps(synthetic_data), encoding="utf-8")
            source_before = source_path.read_bytes()
            run_app(source_path, output_dir)
            results_path = output_dir / "results.json"
            summary_path = output_dir / "summary.md"
            validation_path = output_dir / "validation_report.json"
            self.assertTrue(results_path.is_file())
            self.assertTrue(summary_path.is_file())
            self.assertTrue(validation_path.is_file())
            generated = results_path.read_text(encoding="utf-8") + summary_path.read_text(encoding="utf-8")
            for email in synthetic_data["inbox"]:
                for value in (email["subject"], email["body"]):
                    redacted, flags = redact(value)
                    if flags:
                        self.assertNotEqual(redacted, value)
                        for pattern in (
                            r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
                            r"\d{4}[ -]?\d{4}[ -]?\d{4}",
                            r"\+?\d[\d .()-]{7,}\d",
                        ):
                            for match in re.findall(pattern, value):
                                self.assertNotIn(match, generated)
            self.assertNotIn("example.person@example.test", generated)
            self.assertNotIn("+1 415 555 0132", generated)
            self.assertNotIn("1111 2222 3333", generated)
            self.assertIn("[REDACTED: phone number]", generated)
            self.assertIn("[REDACTED: government ID]", generated)
            output_data = json.loads(results_path.read_text(encoding="utf-8"))
            self.assertEqual(output_data["processed_count"], len(synthetic_data["inbox"]))
            self.assertEqual(len(output_data["results"]), len(synthetic_data["inbox"]))
            self.assertEqual(source_path.read_bytes(), source_before)

    def test_redaction_covers_email_phone_card_and_labeled_identifiers(self):
        sample = "Contact person@example.test, call +1 202 555 0100, PAN ABCDE1234F, card 4111111111111111, passport number A1234567."
        redacted, flags = redact(sample)
        self.assertNotIn("person@example.test", redacted)
        self.assertNotIn("202 555 0100", redacted)
        self.assertNotIn("ABCDE1234F", redacted)
        self.assertNotIn("4111111111111111", redacted)
        self.assertNotIn("A1234567", redacted)
        self.assertIn("possible_email_address", flags)
        self.assertIn("possible_phone_number", flags)
        self.assertIn("possible_government_id", flags)
        self.assertIn("possible_payment_card", flags)
        self.assertIn("possible_sensitive_identifier", flags)

    def test_application_does_not_modify_source_file(self):
        before = self.fixture_path.read_bytes()
        with tempfile.TemporaryDirectory() as temp_dir:
            run_app(self.fixture_path, Path(temp_dir) / "output")
        self.assertEqual(self.fixture_path.read_bytes(), before)
        self.assertEqual(before, self.source_bytes)

    def test_malformed_individual_records_are_reported_without_losing_valid_emails(self):
        malformed = json.loads(self.source_bytes.decode("utf-8"))
        malformed["inbox"].append("not an email object")
        malformed["inbox"].append({"id": "bad-record", "subject": "missing body"})
        malformed["open_tickets_export"]["tickets"].append({"ticket": "invalid"})
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            source_path = temp_path / "input.json"
            output_dir = temp_path / "output"
            source_path.write_text(json.dumps(malformed), encoding="utf-8")
            before = source_path.read_bytes()
            results, report = run_app(source_path, output_dir)
            self.assertEqual(len(results), len(self.data["inbox"]))
            self.assertEqual(report["rejected_email_count"], 2)
            self.assertEqual(report["rejected_ticket_count"], 1)
            self.assertEqual(len(report["rejected_emails"]), 2)
            self.assertTrue((output_dir / "validation_report.json").is_file())
            self.assertEqual(source_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()

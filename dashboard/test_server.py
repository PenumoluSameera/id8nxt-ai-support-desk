import json
import copy
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from unittest.mock import patch

from dashboard.server import DashboardDataError, DashboardHandler, load_dashboard_data
from run import process, write_outputs

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "client-inbox.example.json"


class DashboardDataTests(unittest.TestCase):
    def test_load_dashboard_payload_from_existing_outputs(self):
        payload = load_dashboard_data()
        self.assertEqual(len(payload["emails"]), 24)
        self.assertEqual(payload["overview"]["total_emails"], 24)
        self.assertEqual(payload["overview"]["processed_emails"], 24)
        self.assertEqual(payload["overview"]["safety_escalations"], 1)
        self.assertEqual(payload["validation_report"]["status"], "ok")

    def test_missing_and_invalid_results_are_reported_cleanly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir)
            with self.assertRaisesRegex(DashboardDataError, "missing"):
                load_dashboard_data(output)
            (output / "results.json").write_text("{invalid", encoding="utf-8")
            with self.assertRaisesRegex(DashboardDataError, "invalid JSON"):
                load_dashboard_data(output)

    def test_http_data_endpoint_returns_redacted_json(self):
        data = copy.deepcopy(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))
        data["inbox"].append({
            "id": "m10",
            "received": "2026-01-15T10:15:00+00:00",
            "subject": "Synthetic API privacy check",
            "body": "Contact api.test@example.test, call +1 415 555 0132, sample government ID 1111 2222 3333.",
        })
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir) / "output"
            validation_report = {}
            results = process(data, validation_report)
            write_outputs(data, results, validation_report, output_dir, FIXTURE_PATH.name)
            original_loader = load_dashboard_data
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_address[1]}/api/dashboard-data"
                with patch("dashboard.server.load_dashboard_data", lambda: original_loader(output_dir)):
                    with urlopen(url, timeout=3) as response:
                        payload = json.loads(response.read().decode("utf-8"))
                self.assertEqual(len(payload["emails"]), len(data["inbox"]))
                api_text = json.dumps(payload, ensure_ascii=False)
                self.assertNotIn("api.test@example.test", api_text)
                self.assertNotIn("+1 415 555 0132", api_text)
                self.assertNotIn("1111 2222 3333", api_text)
                self.assertIn("[REDACTED: phone number]", api_text)
                self.assertIn("[REDACTED: government ID]", api_text)
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()

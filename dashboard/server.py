"""Local, read-only HTTP server for the support inbox dashboard."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_ROOT / "output"
sys.path.insert(0, str(PROJECT_ROOT))

from run import redact  # noqa: E402  (import after adding the project root)


class DashboardDataError(Exception):
    """Raised when the primary processed data is unavailable or invalid."""


def _sanitize(value: Any) -> Any:
    """Apply the engine's best-effort redaction to every string returned by the API."""
    if isinstance(value, str):
        return redact(value)[0]
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    if isinstance(value, dict):
        return {key: _sanitize(item) for key, item in value.items()}
    return value


def _load_validation_report(output_dir: Path, embedded: Any) -> dict[str, Any]:
    report_path = output_dir / "validation_report.json"
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if isinstance(report, dict) and isinstance(report.get("status"), str):
            return report
    except (OSError, json.JSONDecodeError):
        pass
    if isinstance(embedded, dict) and isinstance(embedded.get("status"), str):
        return embedded
    return {"status": "unavailable", "message": "Validation report is missing or invalid."}


def load_dashboard_data(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    """Load the generated JSON files and return a redacted dashboard payload."""
    results_path = output_dir / "results.json"
    try:
        document = json.loads(results_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DashboardDataError("Processed results are missing. Run the inbox processor first.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise DashboardDataError("Processed results are unreadable or invalid JSON.") from exc

    if not isinstance(document, dict) or not isinstance(document.get("results"), list):
        raise DashboardDataError("Processed results do not have the expected structure.")
    emails = document["results"]
    if any(not isinstance(row, dict) or not isinstance(row.get("id"), str) for row in emails):
        raise DashboardDataError("One or more processed email records are invalid.")

    safe_emails = _sanitize(emails)
    validation_report = _sanitize(_load_validation_report(output_dir, document.get("validation_report")))
    urgents = sum(1 for row in safe_emails if row.get("urgency") in {"urgent", "high"})
    safety = sum(
        1
        for row in safe_emails
        if "safety_escalation" in (row.get("review_reasons") or []) or row.get("intent") == "safety_issue"
    )
    pending = sum(1 for row in safe_emails if row.get("review_required") is True)
    report_total = validation_report.get("input_email_count")
    total = report_total if isinstance(report_total, int) and report_total >= 0 else len(safe_emails)
    exported_at = document.get("ticket_exported_at")

    return {
        "overview": {
            "total_emails": total,
            "processed_emails": len(safe_emails),
            "urgent_emails": urgents,
            "safety_escalations": safety,
            "pending_reviews": pending,
            "ticket_exported_at": exported_at,
        },
        "validation_report": validation_report,
        "emails": safe_emails,
    }


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "ID8NXT-Dashboard/1.0"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        path = urlsplit(self.path).path
        if path == "/api/dashboard-data":
            try:
                payload = load_dashboard_data()
            except DashboardDataError as exc:
                body = json.dumps({"error": str(exc)}).encode("utf-8")
                self._send(503, body, "application/json; charset=utf-8")
                return
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
            return

        assets = {"/": "index.html", "/styles.css": "styles.css", "/app.js": "app.js"}
        filename = assets.get(path)
        if filename is None:
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        content_type = "text/html; charset=utf-8" if filename.endswith(".html") else "text/css; charset=utf-8" if filename.endswith(".css") else "text/javascript; charset=utf-8"
        try:
            body = (DASHBOARD_DIR / filename).read_bytes()
        except OSError:
            self._send(404, b"Dashboard asset is unavailable.", "text/plain; charset=utf-8")
            return
        self._send(200, body, content_type)

    def do_POST(self) -> None:  # noqa: N802 - approval and drafts are browser-local only
        self._send(405, b"Dashboard is read-only; draft state stays in this browser.", "text/plain; charset=utf-8")

    def log_message(self, _format: str, *_args: Any) -> None:
        # Avoid logging request data or customer information.
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local ID8NXT support dashboard.")
    parser.add_argument("--port", type=int, default=8765, help="Local port (default: 8765)")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    print(f"Dashboard available at http://127.0.0.1:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

"""scripts/export_ai_spend.py writes the markdown report (spec 4 task T035)."""

import importlib.util
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "export_ai_spend.py"
REPORT = "# AI spend\n\nAs of 2026-12-29\n"


def _load():
    """Import the script by file path."""
    spec = importlib.util.spec_from_file_location("export_ai_spend", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Handler(BaseHTTPRequestHandler):
    """Stub AI service answering only the markdown route."""

    def do_GET(self):  # noqa: N802 (http.server naming)
        """Serve the report, or 404."""
        if self.path == "/ai/spend/report.md":
            body = REPORT.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        """Keep test output quiet."""


def test_writes_markdown_to_out_path(tmp_path, monkeypatch) -> None:
    """The report is written to --out."""
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("AI_URL", f"http://127.0.0.1:{server.server_port}")
        out = tmp_path / "docs" / "ai-spend.md"
        assert _load().main(["--out", str(out)]) == 0
        assert out.read_text() == REPORT
    finally:
        server.shutdown()


def test_unreachable_exits_nonzero_with_message(tmp_path, monkeypatch, capsys) -> None:
    """With no AI service the script exits non-zero and says what to do."""
    monkeypatch.setenv("AI_URL", "http://127.0.0.1:9")
    out = tmp_path / "ai-spend.md"
    assert _load().main(["--out", str(out)]) != 0
    assert "Can't reach the AI service" in capsys.readouterr().err
    assert not out.exists()

"""Zero-dependency HTTP server for the Medical Debt Forensic Audit Web App."""

from __future__ import annotations

import json
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..blackbox import parse_forensic_documents, reconstruct_timeline
from ..engine import ForensicAuditEngine
from ..intake import claim_from_mapping, parse_csv_claims, parse_json_claims
from ..reference_data import (
    estimate_fpl_tier,
    load_all_reference_data,
    rating_area_for_county,
)
from ..telemetry import TelemetryStore
from ..templates import TEMPLATE_CATALOG, render_letter


STATIC_DIR = Path(__file__).resolve().parent / "static"
DATA_DIR = Path(__file__).resolve().parents[3] / "data"

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}


class AuditWebApp:
    """Shared application state for the HTTP request handler."""

    def __init__(
        self,
        engine: ForensicAuditEngine | None = None,
        telemetry: TelemetryStore | None = None,
    ) -> None:
        self.engine = engine or ForensicAuditEngine()
        self.telemetry = telemetry or TelemetryStore()


def make_handler(app: AuditWebApp) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class bound to an AuditWebApp instance."""

    class AuditRequestHandler(BaseHTTPRequestHandler):
        server_version = "MedAuditHTTP/1.0"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            # Keep server output concise unless debugging.
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, status: int, content_type: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 5 * 1024 * 1024:
                raise ValueError("Request body is empty or exceeds 5 MB limit")
            raw = self.rfile.read(length).decode("utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError("JSON request body must be an object")
            return parsed

        def do_GET(self) -> None:  # noqa: N802
            parsed_url = urlparse(self.path)
            path = parsed_url.path

            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "rules": [r.rule_id for r in app.engine.registry.list_rules()],
                    },
                )
                return

            if path == "/api/config":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "config": app.engine.config,
                        "rules": [
                            {
                                "rule_id": r.rule_id,
                                "category": r.category,
                                "description": r.description,
                                "order": r.order,
                            }
                            for r in app.engine.registry.list_rules()
                        ],
                        "templates": {
                            k: asdict(v) for k, v in TEMPLATE_CATALOG.items()
                        },
                    },
                )
                return

            if path == "/api/samples":
                cases_file = DATA_DIR / "sample_cases.json"
                csv_file = DATA_DIR / "sample_claims.csv"
                bb_file = DATA_DIR / "sample_blackbox_timeline.json"
                samples_json = (
                    json.loads(cases_file.read_text(encoding="utf-8"))
                    if cases_file.exists()
                    else []
                )
                samples_csv = (
                    csv_file.read_text(encoding="utf-8")
                    if csv_file.exists()
                    else ""
                )
                samples_bb = (
                    json.loads(bb_file.read_text(encoding="utf-8"))
                    if bb_file.exists()
                    else {}
                )
                self._send_json(
                    HTTPStatus.OK,
                    {"cases": samples_json, "csv": samples_csv, "blackbox": samples_bb},
                )
                return

            if path == "/api/telemetry/summary":
                self._send_json(HTTPStatus.OK, app.telemetry.query_aggregated())
                return

            if path == "/api/reference":
                self._send_json(HTTPStatus.OK, load_all_reference_data())
                return

            if path == "/api/lookup/county":
                qs = parse_qs(parsed_url.query)
                query = (qs.get("q") or [""])[0]
                self._send_json(HTTPStatus.OK, rating_area_for_county(query))
                return

            if path == "/api/lookup/fpl":
                qs = parse_qs(parsed_url.query)
                try:
                    hh = int((qs.get("household_size") or ["1"])[0])
                    inc = (qs.get("annual_income_usd") or ["0"])[0]
                    self._send_json(HTTPStatus.OK, estimate_fpl_tier(hh, inc))
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            # Static asset serving
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            candidate = (STATIC_DIR / rel).resolve()
            if STATIC_DIR.resolve() not in candidate.parents or not candidate.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {path}"})
                return

            mime = MIME_TYPES.get(candidate.suffix.lower(), "application/octet-stream")
            self._send_bytes(HTTPStatus.OK, mime, candidate.read_bytes())

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/audit":
                try:
                    claim_data = body.get("claim", body)
                    raw_claim = claim_from_mapping(claim_data, 1)
                    enabled_list = body.get("enabled_rules")
                    enabled_set = set(enabled_list) if isinstance(enabled_list, list) else None

                    report, identity = app.engine.audit(raw_claim, enabled_rules=enabled_set)
                    letters = [
                        render_letter(tid, raw_claim, identity, report)
                        for tid in report.recommended_templates
                    ]
                    self._send_json(
                        HTTPStatus.OK,
                        {"report": report.to_dict(), "letters": letters},
                    )
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/audit/batch":
                try:
                    fmt = str(body.get("format", "json")).lower()
                    content = body.get("content", "")
                    enabled_list = body.get("enabled_rules")
                    enabled_set = set(enabled_list) if isinstance(enabled_list, list) else None

                    if fmt == "csv":
                        claims = parse_csv_claims(str(content))
                    elif fmt == "json":
                        if isinstance(content, (list, dict)):
                            content = json.dumps(content)
                        claims = parse_json_claims(str(content))
                    else:
                        raise ValueError("Unsupported batch format; expected 'json' or 'csv'")

                    results = []
                    band_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
                    for raw_claim in claims:
                        report, identity = app.engine.audit(
                            raw_claim, enabled_rules=enabled_set
                        )
                        band_counts[report.risk_band] = band_counts.get(report.risk_band, 0) + 1
                        letters = [
                            render_letter(tid, raw_claim, identity, report)
                            for tid in report.recommended_templates
                        ]
                        results.append({"report": report.to_dict(), "letters": letters})

                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "total_cases": len(results),
                            "risk_band_counts": band_counts,
                            "results": results,
                        },
                    )
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/letters":
                try:
                    claim_data = body.get("claim", {})
                    template_id = str(body.get("template_id", "")).strip()
                    if not template_id:
                        raise ValueError("template_id is required")
                    raw_claim = claim_from_mapping(claim_data, 1)
                    report, identity = app.engine.audit(raw_claim)
                    letter = render_letter(template_id, raw_claim, identity, report)
                    self._send_json(
                        HTTPStatus.OK,
                        {"letter": letter, "report": report.to_dict()},
                    )
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/telemetry":
                try:
                    event = app.telemetry.record_opt_in(body)
                    self._send_json(
                        HTTPStatus.OK,
                        {"recorded": asdict(event), "summary": app.telemetry.query_aggregated()},
                    )
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/blackbox":
                try:
                    case_id = str(body.get("case_id") or "BLACKBOX-CASE").strip()
                    raw_docs = body.get("documents", [])
                    if not isinstance(raw_docs, list):
                        raise ValueError("documents must be a list")
                    docs = parse_forensic_documents(raw_docs)
                    bb_report = reconstruct_timeline(case_id=case_id, documents=docs)
                    self._send_json(HTTPStatus.OK, bb_report.to_dict())
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown API route: {path}"})

    return AuditRequestHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    app: AuditWebApp | None = None,
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    web_app = app or AuditWebApp()
    handler_cls = make_handler(web_app)
    return ThreadingHTTPServer((host, port), handler_cls)


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the HTTP server and block until interrupted."""
    server = create_server(host=host, port=port)
    actual_host, actual_port = server.server_address[:2]
    print(f"Medical Debt Forensic Audit Web App running at http://{actual_host}:{actual_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()

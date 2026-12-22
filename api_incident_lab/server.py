"""Loopback-only HTTP lab and bounded diagnostic engine (no third-party dependencies)."""
from __future__ import annotations

import argparse
from collections import Counter, deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import socket
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, ProxyHandler, build_opener
from uuid import uuid4

LOG = logging.getLogger("api_incident_lab")
STATIC = Path(__file__).parent / "static"
MAX_BODY = 4096
RETRYABLE = {429, 500, 503}
SCENARIOS = {
    "healthy": ("Normal response", "200"),
    "bad_request": ("Invalid request", "400"),
    "auth": ("Bearer authentication", "200/401"),
    "forbidden": ("Insufficient permission", "403"),
    "not_found": ("Missing endpoint", "404"),
    "rate_limit": ("Quota exhausted", "429"),
    "server_error": ("Unhandled upstream error", "500"),
    "transient": ("Temporary upstream failure", "503 → 200"),
    "timeout": ("Slow upstream", "timeout"),
}
CAUSES = {
    200: ("healthy", "The service returned a successful response.", "Confirm the business response and record the result."),
    400: ("request", "The upstream rejected the request format.", "Validate the schema, required fields and encoding."),
    401: ("authentication", "The upstream rejected missing or invalid credentials.", "Check the credential source, expiry and audience; never log the secret."),
    403: ("authorization", "The credential lacks permission.", "Check scopes, access policy and least privilege; request authorized access."),
    404: ("routing", "The requested resource or route was not found.", "Verify the HTTP method, URL, path version and resource identifier."),
    429: ("rate_limit", "The upstream rejected excess requests.", "Honor Retry-After and use bounded backoff; coordinate client quotas."),
    500: ("upstream", "The upstream returned an internal error.", "Correlate request IDs with server logs; retry only safe, idempotent operations."),
    503: ("availability", "The upstream is temporarily unavailable.", "Check service health, circuit breakers and dependencies; retry safe operations."),
    "timeout": ("latency", "The simulated response exceeded the client timeout.", "Compare client and upstream latency budgets; investigate dependencies."),
    "network": ("network", "The client could not complete the connection.", "Verify local service availability, DNS and network connectivity."),
}


class LabState:
    """Thread-safe, bounded state. No credentials or request bodies stored."""
    def __init__(self):
        self._lock = threading.Lock()
        self._reports = deque(maxlen=100)
        self._quota_window = None
        self._quota_count = 0

    def append(self, report):
        with self._lock:
            self._reports.appendleft(report)
        LOG.info(json.dumps({"event": "diagnostic_completed", "incident_id": report["id"],
                             "scenario": report["scenario"], "outcome": report["outcome"],
                             "attempts": len(report["attempts"]), "duration_ms": report["duration_ms"]}))

    def reports(self):
        with self._lock:
            return list(self._reports)

    def metrics(self):
        reports = self.reports()
        count = len(reports)
        durations = [r["duration_ms"] for r in reports]
        outcomes = Counter(r["outcome"] for r in reports)
        return {
            "window": "latest 100 diagnostics since startup",
            "total": count,
            "successful": outcomes["success"] + outcomes["recovered"],
            "recovered": outcomes["recovered"],
            "failed": outcomes["failure"],
            "attempts": sum(len(r["attempts"]) for r in reports),
            "avg_duration_ms": round(sum(durations) / count, 1) if count else 0,
            "categories": dict(Counter(r["category"] for r in reports)),
        }

    def quota(self):
        """Actual shared fixed-window rate limit: 2 calls per 5 seconds."""
        with self._lock:
            now = time.monotonic()
            if self._quota_window is None or now - self._quota_window >= 5:
                self._quota_window = now
                self._quota_count = 0
            self._quota_count += 1
            if self._quota_count <= 2:
                return True, 0
            remaining = max(1, int(5 - (now - self._quota_window)) + 1)
            return False, remaining


def _unique_json_keys(pairs):
    # PT-BR: Campos repetidos tornariam a validação ambígua.
    # EN: Repeated fields would make validation ambiguous.
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def validate_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object.")
    if set(payload) - {"scenario", "attempts", "credentials"}:
        raise ValueError("Unknown request fields.")
    scenario = payload.get("scenario")
    attempts = payload.get("attempts", 2)
    credentials = payload.get("credentials", "missing")
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("Unknown scenario.")
    if type(attempts) is not int or not 1 <= attempts <= 3:
        raise ValueError("attempts must be an integer from 1 to 3.")
    if not isinstance(credentials, str) or credentials not in {"missing", "invalid", "valid"}:
        raise ValueError("credentials must be missing, invalid or valid.")
    return scenario, attempts, credentials


def diagnose(base_url, scenario, attempts, credentials):
    """Perform real HTTP requests exclusively to the local, hard-coded mock path."""
    incident_id = str(uuid4())
    start = time.monotonic()
    records = []
    opener = build_opener(ProxyHandler({}))
    for attempt in range(1, attempts + 1):
        headers = {"Accept": "application/json", "X-Lab-Attempt": str(attempt)}
        if credentials != "missing":
            # Credenciais fixas são fictícias; nunca aceite um token real do usuário.
            headers["Authorization"] = "Bearer " + ("lab-token" if credentials == "valid" else "invalid-demo")
        req = Request(f"{base_url}/mock/{scenario}", headers=headers, method="GET")
        attempt_start = time.monotonic()
        retry_after = None
        try:
            with opener.open(req, timeout=0.25) as response:
                status = response.status
                response.read(1024)
        except HTTPError as exc:
            status = exc.code
            retry_after = exc.headers.get("Retry-After")
            exc.close()
        except (TimeoutError, socket.timeout):
            status = "timeout"
        except URLError as exc:
            status = "timeout" if isinstance(exc.reason, TimeoutError) else "network"
        except OSError:
            status = "network"
        elapsed = round((time.monotonic() - attempt_start) * 1000, 1)
        can_retry = (status in RETRYABLE or status in {"timeout", "network"}) and attempt < attempts
        delay = min(0.1 * (2 ** (attempt - 1)), 1.0)
        if retry_after:
            # Respeite Retry-After em segundos, mas interrompa se a espera exceder o limite da demonstração.
            try:
                requested_delay = int(retry_after)
                if requested_delay > 1:
                    can_retry = False
                else:
                    delay = max(delay, requested_delay)
            except ValueError:
                can_retry = False
        records.append({
            "number": attempt, "status": status, "duration_ms": elapsed,
            "retry_after": retry_after, "next_retry_ms": round(delay * 1000) if can_retry else None,
        })
        if not can_retry:
            break
        time.sleep(delay)
    final_status = records[-1]["status"]
    # Mesmo que a retentativa funcione, preserve a primeira falha como pista para o diagnóstico.
    cause_status = records[0]["status"] if final_status == 200 and len(records) > 1 else final_status
    category, cause, recommendation = CAUSES.get(cause_status, (
        "unknown", "Unexpected response status.", "Review upstream logs and request contract."
    ))
    outcome = "recovered" if final_status == 200 and len(records) > 1 else ("success" if final_status == 200 else "failure")
    return {
        "id": incident_id, "timestamp": datetime.now(timezone.utc).isoformat(), "scenario": scenario,
        "outcome": outcome, "category": category, "root_cause_hypothesis": cause,
        "recommendation": recommendation, "final_status": final_status,
        "attempts": records, "duration_ms": round((time.monotonic() - start) * 1000, 1),
    }


class LabServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, state=None):
        if address[0] != "127.0.0.1":
            raise ValueError("Bind to 127.0.0.1 only.")
        self.state = state or LabState()
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "IncidentLab/0.1"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *_args):
        # O log padrão de requisições pode expor segredos nos parâmetros da URL.
        pass

    def _json(self, status, payload, extra=None):
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, content, "application/json; charset=utf-8", extra)

    def _send(self, status, body, mime, extra=None):
        try:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            if extra:
                for name, value in extra.items():
                    self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            # Em um timeout simulado, o cliente pode desconectar antes do envio.
            pass

    def _valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _mock(self, scenario):
        extra = {}
        if scenario == "quota":
            allowed, remaining = self.server.state.quota()
            status = 200 if allowed else 429
            if not allowed:
                extra["Retry-After"] = str(remaining)
        elif scenario == "healthy":
            status = 200
        elif scenario == "bad_request":
            status = 400
        elif scenario == "auth":
            status = 200 if self.headers.get("Authorization") == "Bearer lab-token" else 401
            if status == 401:
                extra["WWW-Authenticate"] = 'Bearer realm="lab"'
        elif scenario == "forbidden":
            status = 403
        elif scenario == "not_found":
            status = 404
        elif scenario == "rate_limit":
            status = 429
            extra["Retry-After"] = "1"
        elif scenario == "server_error":
            status = 500
        elif scenario == "transient":
            status = 503 if self.headers.get("X-Lab-Attempt") != "2" and self.headers.get("X-Lab-Attempt") != "3" else 200
        elif scenario == "timeout":
            time.sleep(0.55)
            status = 200
        else:
            self._json(404, {"error": "Mock scenario not found."})
            return
        self._json(status, {"simulated": True, "scenario": scenario, "status": status}, extra)

    def do_GET(self):
        if not self._valid_host():
            self._json(400, {"error": "Invalid Host."})
            return
        path = self.path.split("?", 1)[0]
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.css": ("app.css", "text/css; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript; charset=utf-8")}
        if path in assets:
            filename, mime = assets[path]
            self._send(200, (STATIC / filename).read_bytes(), mime)
        elif path == "/health":
            self._json(200, {"status": "ok"})
        elif path == "/api/scenarios":
            self._json(200, [{"id": k, "label": v[0], "expected": v[1]} for k, v in SCENARIOS.items()])
        elif path == "/api/metrics":
            self._json(200, self.server.state.metrics())
        elif path == "/api/incidents":
            self._json(200, self.server.state.reports())
        elif path.startswith("/mock/"):
            self._mock(path.removeprefix("/mock/"))
        else:
            self._json(404, {"error": "Route not found."})

    def do_POST(self):
        if not self._valid_host():
            self._json(400, {"error": "Invalid Host."})
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            self._json(403, {"error": "Cross-origin requests are not permitted."})
            return
        if self.path != "/api/diagnose":
            self._json(404, {"error": "Route not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"error": "Expected application/json."})
            return
        lengths = self.headers.get_all("Content-Length", [])
        # PT-BR: O laboratório aceita apenas corpos de tamanho definido, sem framing ambíguo.
        # EN: The lab accepts only fixed-length bodies without ambiguous framing.
        if len(lengths) > 1 or self.headers.get("Transfer-Encoding") is not None:
            self._json(400, {"error": "Ambiguous or unsupported request framing."})
            return
        try:
            size = int(lengths[0]) if lengths else 0
        except ValueError:
            size = -1
        if not 0 < size <= MAX_BODY:
            self._json(413, {"error": "Invalid request body size."})
            return
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete request body.")
            payload = json.loads(raw, object_pairs_hook=_unique_json_keys)
            scenario, attempts, credentials = validate_payload(payload)
        except (ValueError, UnicodeDecodeError, RecursionError, TimeoutError) as exc:
            # Não devolva o conteúdo enviado na mensagem de erro.
            self._json(400, {"error": str(exc) if type(exc) is ValueError else "Invalid JSON body."})
            return
        report = diagnose(f"http://127.0.0.1:{self.server.server_port}", scenario, attempts, credentials)
        self.server.state.append(report)
        self._json(200, report)


def main():
    parser = argparse.ArgumentParser(description="Local API incident troubleshooting laboratory")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with LabServer(("127.0.0.1", args.port)) as server:
        print(f"API Incident Lab: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

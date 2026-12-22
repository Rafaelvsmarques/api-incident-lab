"""Unit and integration tests using a genuine loopback HTTP server."""
import json
import http.client
import socket
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api_incident_lab.server import LabServer, LabState, validate_payload


class ValidationTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(validate_payload({"scenario": "healthy"}), ("healthy", 2, "missing"))

    def test_invalid_payloads(self):
        cases = [None, [], {"scenario": "https://other.site"}, {"scenario": []},
                 {"scenario": "healthy", "attempts": True}, {"scenario": "healthy", "attempts": 4},
                 {"scenario": "healthy", "credentials": "real-secret"},
                 {"scenario": "healthy", "extra": "unknown"}]
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_payload(payload)

    def test_bounded_history(self):
        state = LabState()
        for i in range(105):
            state.append({"id": str(i), "scenario": "healthy", "outcome": "success", "attempts": [],
                          "duration_ms": 10, "category": "healthy"})
        self.assertEqual(len(state.reports()), 100)
        self.assertEqual(state.reports()[0]["id"], "104")
        self.assertEqual(state.metrics()["successful"], 100)


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LabServer(("127.0.0.1", 0))
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def call(self, path, body=None, headers=None):
        headers = dict(headers or {})
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        req = Request(self.base + path, data=data, headers=headers)
        try:
            with urlopen(req, timeout=8) as response:
                return response.status, json.loads(response.read()), response.headers
        except HTTPError as exc:
            return exc.code, json.loads(exc.read()), exc.headers

    def run_diagnostic(self, scenario, **extra):
        status, body, _ = self.call("/api/diagnose", {"scenario": scenario, **extra})
        self.assertEqual(status, 200)
        return body

    def test_health_and_dashboard(self):
        self.assertEqual(self.call("/health")[1], {"status": "ok"})
        with urlopen(self.base + "/", timeout=2) as response:
            self.assertIn(b"Incident diagnostics", response.read())
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(len(self.call("/api/scenarios")[1]), 9)

    def test_healthy(self):
        body = self.run_diagnostic("healthy")
        self.assertEqual((body["outcome"], body["final_status"], len(body["attempts"])), ("success", 200, 1))

    def test_invalid_authentication_is_not_retried(self):
        for credentials in ("missing", "invalid"):
            with self.subTest(credentials=credentials):
                body = self.run_diagnostic("auth", credentials=credentials, attempts=3)
                self.assertEqual((body["final_status"], len(body["attempts"])), (401, 1))

    def test_valid_authentication_is_not_logged(self):
        body = self.run_diagnostic("auth", credentials="valid")
        self.assertEqual(body["final_status"], 200)
        self.assertNotIn("lab-token", json.dumps(body))
        self.assertNotIn("credentials", body)

    def test_nonretryable_client_errors(self):
        for scenario, expected in (("bad_request", 400), ("forbidden", 403), ("not_found", 404)):
            with self.subTest(scenario=scenario):
                body = self.run_diagnostic(scenario, attempts=3)
                self.assertEqual((body["final_status"], len(body["attempts"])), (expected, 1))

    def test_transient_recovery(self):
        body = self.run_diagnostic("transient", attempts=3)
        self.assertEqual(body["outcome"], "recovered")
        self.assertEqual([a["status"] for a in body["attempts"]], [503, 200])
        self.assertEqual(body["category"], "availability")
        self.assertEqual(body["attempts"][0]["next_retry_ms"], 100)

    def test_persistent_server_error(self):
        body = self.run_diagnostic("server_error", attempts=3)
        self.assertEqual(body["outcome"], "failure")
        self.assertEqual([a["status"] for a in body["attempts"]], [500, 500, 500])

    def test_rate_limit_honors_retry_after(self):
        body = self.run_diagnostic("rate_limit", attempts=2)
        self.assertEqual([a["status"] for a in body["attempts"]], [429, 429])
        self.assertEqual(body["attempts"][0]["next_retry_ms"], 1000)
        self.assertGreaterEqual(body["duration_ms"], 1000)

    def test_real_quota(self):
        self.assertEqual(self.call("/mock/quota")[0], 200)
        self.assertEqual(self.call("/mock/quota")[0], 200)
        status, _, headers = self.call("/mock/quota")
        self.assertEqual(status, 429)
        self.assertGreaterEqual(int(headers["Retry-After"]), 1)

    def test_timeout(self):
        body = self.run_diagnostic("timeout", attempts=2)
        self.assertEqual(body["final_status"], "timeout")
        self.assertEqual(len(body["attempts"]), 2)
        self.assertEqual(body["category"], "latency")

    def test_bad_request_and_cross_origin(self):
        self.assertEqual(self.call("/api/diagnose", {"scenario": "unknown"})[0], 400)
        self.assertEqual(self.call("/api/diagnose", {"scenario": "healthy"}, {"Origin": "https://untrusted.invalid"})[0], 403)
        self.assertEqual(self.call("/health", headers={"Host": "untrusted.invalid"})[0], 400)

    def test_truncated_request_body_is_not_executed(self):
        before = self.call("/api/metrics")[1]["total"]
        body = b'{"scenario":"healthy"}'
        host = f"127.0.0.1:{self.server.server_port}"
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=3) as client:
            headers = (f"POST /api/diagnose HTTP/1.0\r\nHost: {host}\r\n"
                       f"Content-Type: application/json\r\nContent-Length: {len(body) + 5}\r\n\r\n")
            client.sendall(headers.encode("ascii") + body)
            client.shutdown(socket.SHUT_WR)
            response = http.client.HTTPResponse(client)
            response.begin()
            try:
                self.assertEqual(response.status, 400)
            finally:
                response.close()
        self.assertEqual(self.call("/api/metrics")[1]["total"], before)

    def test_ambiguous_post_input_is_not_executed(self):
        before = self.call("/api/metrics")[1]["total"]
        port = self.server.server_port
        payload = b'{"scenario":"healthy"}'
        duplicate = b'{"scenario":"timeout","scenario":"healthy"}'
        cases = [
            (duplicate, [("Content-Length", str(len(duplicate)))]),
            (payload, [("Content-Length", str(len(payload))), ("Content-Length", "3")]),
            (payload, [("Content-Length", str(len(payload))), ("Transfer-Encoding", "chunked")]),
        ]
        for body, headers in cases:
            with self.subTest(headers=headers):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    connection.putrequest("POST", "/api/diagnose")
                    connection.putheader("Content-Type", "application/json")
                    for name, value in headers:
                        connection.putheader(name, value)
                    connection.endheaders(body)
                    with connection.getresponse() as response:
                        self.assertEqual(response.status, 400)
                        self.assertIn("error", json.loads(response.read()))
                finally:
                    connection.close()
        self.assertEqual(self.call("/api/metrics")[1]["total"], before)

    def test_metrics_and_history(self):
        before = self.call("/api/metrics")[1]["total"]
        body = self.run_diagnostic("healthy")
        metrics = self.call("/api/metrics")[1]
        reports = self.call("/api/incidents")[1]
        self.assertEqual(metrics["total"], before + 1)
        self.assertEqual(reports[0]["id"], body["id"])
        self.assertEqual(metrics["total"], metrics["successful"] + metrics["failed"])


if __name__ == "__main__":
    unittest.main()

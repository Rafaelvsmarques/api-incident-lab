"""Valida consultas SQL, falta de evidência e isolamento do laboratório."""
import os
import json
import sqlite3
import subprocess
import sys
import unittest

from api_incident_lab.triage import investigate, open_fixture


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.db = open_fixture()
        self.addCleanup(self.db.close)

    def test_join_preserves_all_tickets(self):
        result = investigate(self.db)
        self.assertEqual(len(result["tickets"]), 4)
        self.assertEqual(result["unmatched_events_global"], 1)

    def test_repeated_upstream_failure(self):
        case = investigate(self.db, "LAB-101")["tickets"][0]
        self.assertEqual((case["events"], case["upstream_errors"], case["last_status"]), (2, 2, 503))
        self.assertIn("N3", case["next_step"])
        self.assertEqual([event["status"] for event in case["timeline"]], [503, 503])

    def test_permission_error(self):
        case = investigate(self.db, "LAB-102")["tickets"][0]
        self.assertEqual((case["access_errors"], case["upstream_errors"]), (1, 0))
        self.assertIn("autenticação", case["next_step"])

    def test_recovered_is_not_persistent_error(self):
        case = investigate(self.db, "LAB-103")["tickets"][0]
        self.assertEqual(case["last_status"], 200)
        self.assertEqual(case["upstream_errors"], 1)
        self.assertIn("recuperada", case["next_step"])

    def test_missing_evidence_is_not_success(self):
        case = investigate(self.db, "LAB-104")["tickets"][0]
        self.assertEqual(case["events"], 0)
        self.assertIsNone(case["last_status"])
        self.assertIsNone(case["max_latency_ms"])
        self.assertEqual(case["timeline"], [])
        self.assertIn("não concluir", case["next_step"])

    def test_unknown_and_sql_injection_are_rejected(self):
        for identifier in ("invalid", "' OR 1=1 --", "", 123):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                investigate(self.db, identifier)

    def test_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute("DELETE FROM ticket")
        self.assertEqual(len(investigate(self.db)["tickets"]), 4)

    def test_cli(self):
        run = subprocess.run(
            [sys.executable, "-m", "api_incident_lab.triage", "--ticket", "LAB-103"],
            capture_output=True, text=True, check=True, timeout=10,
            encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}
        )
        self.assertEqual(json.loads(run.stdout)["tickets"][0]["last_status"], 200)


if __name__ == "__main__":
    unittest.main()

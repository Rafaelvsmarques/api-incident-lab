"""Executa as requisições da coleção contra o servidor local, sem cliente externo."""
import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api_incident_lab.server import LabServer

COLLECTION = Path(__file__).resolve().parents[1] / "collections" / "api-incident-lab.postman_collection.json"


class CollectionTests(unittest.TestCase):
    def test_collection_requests(self):
        data = json.loads(COLLECTION.read_text(encoding="utf-8"))
        self.assertEqual(data["variable"][0]["value"], "http://127.0.0.1:8080")
        server = LabServer(("127.0.0.1", 0))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        expectations = {
            "Saúde": (200, "status", "ok"),
            "Resposta saudável": (200, "final_status", 200),
            "Autenticação ausente": (200, "final_status", 401),
            "Recuperação transitória": (200, "outcome", "recovered"),
            "Cenário inválido": (400, None, None),
        }
        try:
            self.assertEqual({i["name"] for i in data["item"]}, set(expectations))
            for item in data["item"]:
                with self.subTest(item=item["name"]):
                    req = item["request"]
                    self.assertTrue(req["url"].startswith("{{baseUrl}}/"))
                    local = req["url"].replace("{{baseUrl}}", f"http://127.0.0.1:{server.server_port}")
                    body = req.get("body", {}).get("raw")
                    headers = {h["key"]: h["value"] for h in req["header"]}
                    try:
                        with urlopen(Request(local, method=req["method"], headers=headers,
                                             data=body.encode() if body else None), timeout=5) as response:
                            code, output = response.status, json.loads(response.read())
                    except HTTPError as err:
                        with err:
                            code, output = err.code, json.loads(err.read())
                    expected_code, field, value = expectations[item["name"]]
                    self.assertEqual(code, expected_code)
                    if field:
                        self.assertEqual(output[field], value)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

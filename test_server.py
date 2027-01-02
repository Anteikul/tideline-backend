import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import server

BANK = server.load_questions(Path(__file__).with_name("questions.json"))


class DiveTest(unittest.TestCase):
    def setUp(self):
        self.clock = 0
        patcher = patch("server.now", lambda: self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backend = server.Backend(BANK)
        self.state = self.backend.start({"locale": "cs"})

    def move(self, action, text=None):
        self.state = self.backend.play({
            "id": self.state["id"], "revision": self.state["revision"], "action": action, "text": text})
        return self.state

    def rejects(self, code, action, text=None):
        with self.assertRaises(server.GameError) as caught:
            self.move(action, text)
        self.assertEqual(caught.exception.code, code)

    def spelling(self, tier):
        question = next(q for q in BANK if q["text"]["cs"] == self.state["question"])
        return next(name for name, t in question["accepted"].values() if t == tier)

    def test_five_answers_add_up(self):
        for tier in range(5):
            self.assertTrue(self.state["waiting"])
            self.assertNotIn("question", self.state)
            self.move("ready")
            self.assertEqual(self.move("answer", "definitely wrong")["status"], "unknown")
            self.move("answer", self.spelling(tier).upper())
            self.assertEqual((self.state["status"], self.state["answer"]["tier"]), ("accepted", tier))
            self.move("next")
        self.assertTrue(self.state["finished"])
        self.assertEqual((self.state["round"], self.state["depth"]), (6, 200 + 400 + 700 + 1100 + 1600))
        self.rejects(409, "ready")

    def test_clock_decides(self):
        self.clock = 60_000  # The cast takes as long as it takes, the question still gets 30 seconds.
        self.assertEqual(self.move("ready")["remainingMs"], 30_000)
        self.rejects(409, "next")
        self.clock += 29_999
        self.assertEqual(self.move("answer", self.spelling(0))["remainingMs"], 1)
        self.clock += 5_000
        self.assertEqual(self.move("next")["remainingMs"], 30_000)
        self.move("ready")
        self.clock += 30_000
        self.assertEqual(self.move("answer", self.spelling(0))["status"], "timeout")
        self.move("next")
        self.assertTrue(self.state["history"][1]["timedOut"])
        self.assertEqual(self.state["depth"], 200)

    def test_order_and_expiry(self):
        self.rejects(409, "answer", "Mars")
        self.rejects(400, "hint")
        stale = dict(self.state)
        self.move("ready")
        for text in (None, 42, "", "?!", "x" * 91):
            self.rejects(400, "answer", text)
        self.assertEqual(self.backend.play({**stale, "action": "ready"})["status"], "sync")
        self.move("answer", self.spelling(5))
        self.rejects(409, "answer", self.spelling(0))
        self.clock += server.GAME_LIFETIME_MS
        self.rejects(410, "next")

    def test_matching(self):
        architects = BANK[0]
        for text in ("Leonardo da Vinci", "DAVINCI", " da-vinci ", "leonardo", "Gaudi", "Gočár", "gocar"):
            self.assertTrue(server.check_answer(architects, text), text)
        self.assertIsNone(server.check_answer(architects, "Mars"))
        self.assertEqual(server.check_answer(BANK[3], "ameryka polnocna"), ("Ameryka Północna", 2))

    def test_mistakes_in_questions_are_reported(self):
        good = json.loads(Path(__file__).with_name("questions.json").read_text("utf-8"))
        repeated = json.loads(json.dumps(good))
        repeated[0]["answers"][5].append("GAUDI")
        for bad in (good[:4], [{**good[0], "answers": [["A"]]}] * 5, repeated):
            with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as file:
                json.dump(bad, file)
                file.flush()
                with self.assertRaises(ValueError):
                    server.load_questions(file.name)


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = server.make_server("127.0.0.1", 0, BANK)
        cls.server.RequestHandlerClass = type("Quiet", (server.Handler,), {"log_message": lambda *_: None})
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_requests(self):
        self.assertEqual(self.request("GET", "/healthz"), (200, {"ok": True}))
        code, state = self.request("POST", "/api/start", json.dumps({"locale": "pl", "first": "anything"}))
        self.assertEqual((code, state["locale"], state["levels"][0]["name"]), (200, "pl", "Pospolita"))
        code, state = self.request("POST", "/api/play", json.dumps({"id": state["id"], "revision": 0, "action": "ready"}))
        self.assertEqual((code, state["revision"]), (200, 1))
        for path, body, expected in (
                ("/api/start", "{", 400), ("/api/start", "[]", 400), ("/api/start", "[" * 2000, 400),
                ("/api/start", b"\xff", 400), ("/api/start", "x" * 2049, 413), ("/api/play", "{}", 410),
                ("/api/play", json.dumps({"id": ["list"]}), 410), ("/api/other", "{}", 404)):
            code, answer = self.request("POST", path, body)
            self.assertEqual(code, expected, (path, body[:20]))
            self.assertIn("error", answer)
        self.assertEqual(self.request("POST", "/api/start", json.dumps({"locale": ["cs"]}))[1]["locale"], "en")


if __name__ == "__main__":
    unittest.main()

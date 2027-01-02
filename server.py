"""Example backend for Tideline. Python standard library only, games live in memory."""
import json
import os
import random
import secrets
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# The frontend expects five rounds, 30 seconds per question and six rarity tiers.
ROUNDS = 5
QUESTION_MS = 30_000
METRES = (200, 400, 700, 1100, 1600, 2200)
RARITIES = {
    "en": ("Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"),
    "cs": ("Běžná", "Neobvyklá", "Vzácná", "Epická", "Legendární", "Mýtická"),
    "sk": ("Bežná", "Nezvyčajná", "Vzácna", "Epická", "Legendárna", "Mýtická"),
    "de": ("Häufig", "Ungewöhnlich", "Selten", "Episch", "Legendär", "Mythisch"),
    "pl": ("Pospolita", "Nietypowa", "Rzadka", "Epicka", "Legendarna", "Mityczna"),
}
MAX_TEXT = 90
MAX_BODY = 2048
MAX_GAMES = 2000
GAME_LIFETIME_MS = 30 * 60 * 1000


class GameError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def now():
    return int(time.monotonic() * 1000)


def normalize(text):
    """Make "Da Vinci", "da-vinci" and "DAVINCI" equal and ignore accents."""
    text = unicodedata.normalize("NFKD", text).casefold().translate({ord("ł"): "l", ord("ø"): "o"})
    return "".join(c for c in text if c.isalnum())


def load_questions(path):
    """Read the questions and index every accepted spelling as {"davinci": ("da Vinci", 0)}."""
    questions = []
    for item in json.loads(Path(path).read_text("utf-8")):
        title = item["question"]["en"]
        if len(item["answers"]) != len(METRES):
            raise ValueError(f"{title} Expected {len(METRES)} rows of answers, one per tier.")
        accepted = {}
        for tier, row in enumerate(item["answers"]):
            for answer in row:
                # Reversed, so the first of two spellings that look the same is displayed.
                spellings = {normalize(s): (s.strip(), tier) for s in reversed(answer.split("/"))}
                if "" in spellings or spellings.keys() & accepted.keys():
                    raise ValueError(f"{title} Empty or repeated answer: {answer}")
                if any(len(name) > MAX_TEXT for name, _ in spellings.values()):
                    raise ValueError(f"{title} Name longer than {MAX_TEXT} characters: {answer}")
                accepted.update(spellings)
        questions.append({"text": item["question"], "accepted": accepted})
    if len(questions) < ROUNDS:
        raise ValueError(f"Add at least {ROUNDS} questions.")
    return questions


def check_answer(question, text):
    """Return (name to display, tier) or None. Put your own rules, database or service here."""
    return question["accepted"].get(normalize(text))


class Game:
    def __init__(self, questions, locale):
        self.id = secrets.token_urlsafe(16)
        self.lock = threading.Lock()
        self.locale = locale
        self.questions = random.sample(questions, ROUNDS)
        self.revision = 0
        self.deadline = None  # None until the player's lure lands and "ready" arrives.
        self.answer = None
        self.history = []
        self.expires = now() + GAME_LIFETIME_MS

    def question_text(self):
        text = self.questions[len(self.history)]["text"]
        return text.get(self.locale, text["en"])

    def remaining(self):
        if self.answer:
            return self.answer["remainingMs"]
        return QUESTION_MS if self.deadline is None else max(0, self.deadline - now())

    def snapshot(self, status):
        """The full state the frontend needs after every move. It never contains other answers."""
        finished = len(self.history) == ROUNDS
        waiting = not finished and self.deadline is None
        caught = [item["answer"] for item in self.history] + [self.answer]
        state = {
            "id": self.id, "revision": self.revision, "locale": self.locale, "status": status,
            "round": len(self.history) + 1, "total": ROUNDS, "waiting": waiting, "finished": finished,
            "remainingMs": None if finished else self.remaining(),
            "depth": sum(answer["metres"] for answer in caught if answer),
            "answer": self.answer, "history": self.history,
            "levels": [{"name": n, "metres": m} for n, m in zip(RARITIES[self.locale], METRES)],
        }
        if not waiting and not finished:
            state["question"] = self.question_text()
        return state

    def play(self, revision, action, text):
        if revision != self.revision:  # A repeated or late request. Send the current state again.
            return self.snapshot("sync")
        if action not in ("ready", "answer", "next"):
            raise GameError(400, "Unknown action.")
        if len(self.history) == ROUNDS:
            raise GameError(409, "This dive already ended.")
        remaining = self.remaining()
        status = action
        if action == "ready":
            if self.deadline is not None:
                raise GameError(409, "This question is already open.")
            self.deadline = now() + QUESTION_MS
        elif self.deadline is None:
            raise GameError(409, "Wait for the dive to finish.")
        elif action == "answer":
            if self.answer:
                raise GameError(409, "Already answered.")
            if remaining == 0:
                return self.snapshot("timeout")
            if not isinstance(text, str) or len(text) > MAX_TEXT or not normalize(text):
                raise GameError(400, "Enter a name or word.")
            match = check_answer(self.questions[len(self.history)], text)
            if not match:
                return self.snapshot("unknown")
            name, tier = match
            self.answer = {"name": name, "tier": tier, "metres": METRES[tier], "remainingMs": remaining}
            status = "accepted"
        else:
            if not self.answer and remaining > 0:
                raise GameError(409, "This question is still open.")
            self.history.append({
                "question": self.question_text(), "answer": self.answer, "timedOut": not self.answer})
            self.answer = self.deadline = None
        self.revision += 1
        self.expires = now() + GAME_LIFETIME_MS
        return self.snapshot(status)


class Backend:
    def __init__(self, questions):
        self.questions = questions
        self.games = {}
        self.lock = threading.Lock()

    def start(self, data):
        locale = str(data.get("locale"))
        game = Game(self.questions, locale if locale in RARITIES else "en")
        with self.lock:
            self.games = {key: g for key, g in self.games.items() if g.expires > now()}
            if len(self.games) >= MAX_GAMES:
                raise GameError(503, "All dive slots are occupied. Try again shortly.")
            self.games[game.id] = game
        return game.snapshot("start")

    def play(self, data):
        with self.lock:
            game = self.games.get(str(data.get("id")))
        if not game or game.expires <= now():
            raise GameError(410, "This dive expired. Start a new one.")
        with game.lock:
            return game.play(data.get("revision"), data.get("action"), data.get("text"))


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # Seconds before a silent connection is dropped.

    def do_GET(self):
        ok = self.path == "/healthz"
        self.reply(200 if ok else 404, {"ok": True} if ok else {"error": "Not found."})

    def do_POST(self):
        backend = self.server.backend
        try:
            move = {"/api/start": backend.start, "/api/play": backend.play}.get(self.path)
            if not move:
                raise GameError(404, "Not found.")
            self.reply(200, move(self.read_json()))
        except GameError as error:
            self.reply(error.code, {"error": str(error)})

    def read_json(self):
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal():
            raise GameError(411, "Content-Length required.")
        if int(length) > MAX_BODY:
            raise GameError(413, "Request too large.")
        try:
            data = json.loads(self.rfile.read(int(length)))
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            raise GameError(400, "Invalid JSON.")
        return data

    def reply(self, code, body):
        body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def make_server(host, port, questions):
    server = ThreadingHTTPServer((host, port), Handler)
    server.backend = Backend(questions)
    return server


if __name__ == "__main__":
    address = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8080"))
    bank = load_questions(Path(__file__).with_name("questions.json"))
    print(f"{len(bank)} questions ready on http://{address[0]}:{address[1]}/api", flush=True)
    try:
        make_server(*address, bank).serve_forever()
    except KeyboardInterrupt:
        pass

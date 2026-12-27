"""Serve the marking page and save marks.

Usage: python review.py           Gemma's cards, http://127.0.0.1:8321
       python review.py claude    Claude's cards, http://127.0.0.1:8322
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
CLAUDE = sys.argv[1:] == ["claude"]
PORT = 8322 if CLAUDE else 8321
CARDS = HERE / "data" / ("cards-claude" if CLAUDE else "cards")
MARKS = HERE / "data" / ("marks-claude.json" if CLAUDE else "marks.json")
CHOICES = {"learned", "shallow", "wrong"}


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def cards():
    order = [a["id"] for a in load(HERE / "articles.json", [])]
    found = [load(CARDS / f"{i}.json", None) for i in order]
    return [c for c in found if c]


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", status=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.reply((HERE / "review.html").read_bytes(), "text/html")
        elif self.path == "/data":
            self.reply({"cards": cards(), "marks": load(MARKS, {})})
        else:
            self.reply({"error": "not found"}, status=404)

    def do_POST(self):
        # Requiring JSON stops other websites from posting marks through the browser.
        if self.path != "/marks" or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "bad request"}, status=400)
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            card, mark, note = body["id"], body["mark"], str(body.get("note", ""))[:2000]
        except (KeyError, TypeError, ValueError):
            return self.reply({"error": "bad request"}, status=400)
        if card not in {c["id"] for c in cards()} or mark not in CHOICES | {None}:
            return self.reply({"error": "bad request"}, status=400)
        marks = load(MARKS, {})
        marks[card] = {"mark": mark, "note": note}
        MARKS.write_text(json.dumps(marks, indent=1, ensure_ascii=False), encoding="utf-8")
        self.reply(marks)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Marking page: http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

"""The feed. Run: python server.py, then open http://127.0.0.1:8330"""
import json
import os
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

import writer
from model import LABELS, TOPICS, Taste, reward
from starter import STARTER

HERE = Path(__file__).parent
DATA = Path(os.environ.get("FEED_DATA", HERE / "data"))
PORT = int(os.environ.get("FEED_PORT", 8330))
MODEL_VERSION = "bandit-3"
LOW_STOCK = 15      # Order more previews when fewer unseen ones than this are left.
BATCH = 12
DAILY_CALLS = 25    # Most times a day the app may call Claude, to protect your plan's limits.
KEEP_FOR_LIKES = 10  # Restocking leaves this many of the day's calls for cards you like.
CALLS_PER_JOB = 2   # One call to write, one to fact-check.
COME_BACK = 1800    # Seconds before a card you passed may return, once new ones run out.
REMEMBER = 40       # Cards kept in each feed when you reopen the app.
MOST_SHOWS = 3      # Times a card you keep passing may be shown.
RETRY_AFTER = 600   # Seconds to wait after a failure before ordering stock again.

APP_FILES = {"/manifest.json": "application/manifest+json", "/sw.js": "text/javascript",
             "/icon-180.png": "image/png", "/icon-192.png": "image/png", "/icon-512.png": "image/png"}

TABLES = """
CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, topic TEXT, angle TEXT, hook TEXT UNIQUE, answer TEXT,
  parent INTEGER, lesson TEXT, created REAL);
CREATE TABLE IF NOT EXISTS views (id TEXT PRIMARY KEY, card INTEGER, served REAL, why TEXT, model TEXT,
  liked INTEGER DEFAULT 0, opened INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0, seconds REAL DEFAULT 0, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, kind TEXT, card INTEGER, status TEXT, error TEXT, started REAL, finished REAL);
"""
lock = threading.RLock()
wake = threading.Event()
rng = np.random.default_rng()


def phone_address():
    """This computer's private Tailscale name, or None if Tailscale isn't set up."""
    program = shutil.which("tailscale") or r"C:\Program Files\Tailscale\tailscale.exe"
    try:
        found = subprocess.run([program, "status", "--json"], capture_output=True, text=True, encoding="utf-8", timeout=10)
        return json.loads(found.stdout)["Self"]["DNSName"].rstrip(".").lower() or None
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None


def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "feed.db", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(TABLES)
    # Older databases lack these columns.
    if "visual" not in [r["name"] for r in db.execute("PRAGMA table_info(cards)")]:
        db.execute("ALTER TABLE cards ADD COLUMN visual TEXT")
        db.executemany("UPDATE cards SET visual = ? WHERE hook = ?", [(json.dumps(row[4], ensure_ascii=False), row[2]) for row in STARTER])
    if "place" not in [r["name"] for r in db.execute("PRAGMA table_info(views)")]:
        db.execute("ALTER TABLE views ADD COLUMN place TEXT DEFAULT 'swipe'")
    if "feed" not in [r["name"] for r in db.execute("PRAGMA table_info(views)")]:
        db.execute("ALTER TABLE views ADD COLUMN feed TEXT")     # Which tab it was in: '' is For you, otherwise a topic.
        db.execute("ALTER TABLE views ADD COLUMN visited REAL")  # When you last landed on it.
    if not db.execute("SELECT 1 FROM cards").fetchone():
        add_cards(db, [dict(zip(("topic", "angle", "hook", "answer", "visual"), row)) for row in STARTER])
    db.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")
    db.commit()
    return db


def add_cards(db, cards, parent=None):
    db.executemany("INSERT OR IGNORE INTO cards (topic, angle, hook, answer, visual, parent, created) VALUES (?,?,?,?,?,?,?)",
                   [(c["topic"], c["angle"], c["hook"], c["answer"],
                     json.dumps(c["visual"], ensure_ascii=False) if c.get("visual") else None, parent, time.time()) for c in cards])


def rows(sql, *args):
    return [dict(r) for r in db.execute(sql, args)]


def history():
    """Every card you reacted to or swiped past, oldest first. Small cards under "More like this" count only if opened."""
    return rows("SELECT c.topic, c.angle, c.parent, v.* FROM views v JOIN cards c ON c.id = v.card "
                "WHERE v.liked OR v.opened OR v.hidden OR (v.done AND v.place = 'swipe') ORDER BY v.served")


def learned(past):
    return Taste([(v, reward(v)) for v in past])


def unseen():
    return rows("SELECT * FROM cards WHERE id NOT IN (SELECT card FROM views WHERE liked OR opened OR hidden "
                "OR (place = 'swipe' AND (done OR feed IS NOT NULL)))")


def passed_before(wait=COME_BACK, most=MOST_SHOWS):
    """Cards you saw a while ago and didn't open. They may come back when there is nothing new."""
    return rows("SELECT * FROM cards WHERE id IN (SELECT card FROM views WHERE place = 'swipe' OR liked OR opened OR hidden "
                "GROUP BY card HAVING MAX(served) < ? AND COUNT(*) < ? AND MIN(done) AND NOT MAX(liked OR opened OR hidden))", time.time() - wait, most)


def show_card(card):
    return {**{k: card[k] for k in ("id", "topic", "angle", "hook", "answer")}, "visual": json.loads(card["visual"] or "null"),
            "topic_label": LABELS[card["topic"]], "angle_label": LABELS[card["angle"]], "followup": bool(card["parent"])}


def order(kind, card=None):
    db.execute("INSERT INTO jobs (kind, card, status) VALUES (?,?,'queued')", (kind, card))
    wake.set()


def calls_today():
    midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
    return db.execute("SELECT COUNT(*) FROM jobs WHERE started > ?", (midnight,)).fetchone()[0] * CALLS_PER_JOB


def restock():
    busy = db.execute("SELECT 1 FROM jobs WHERE kind = 'stock' AND (status IN ('queued','running') "
                      "OR (status = 'failed' AND finished > ?))", (time.time() - RETRY_AFTER,)).fetchone()
    if len(unseen()) < LOW_STOCK and not busy and calls_today() < DAILY_CALLS - KEEP_FOR_LIKES:
        order("stock")


def next_cards(n=1, topic=None, near=None, drop=(), have=()):
    """Pick the next n cards. topic is the tab you are on. near finds cards related to one you opened.
    have lists the cards already on the page. drop lists waiting cards to choose again."""
    with lock:
        # Only ever drops a card you haven't landed on, which was chosen before your latest reaction.
        db.executemany("DELETE FROM views WHERE id = ? AND visited IS NULL AND NOT (done OR liked OR opened OR hidden)", [(str(v),) for v in drop])
        past, picked, have = history(), [], {*have, near}
        taste = learned(past)
        source = db.execute("SELECT topic FROM cards WHERE id = ?", (near,)).fetchone() if near else None
        for _ in range(min(max(int(n), 1), 12)):
            pool = []
            # You asked for this topic, so cards you passed earlier can return right away.
            older = passed_before(0, 10**6) if topic or near else passed_before()
            for cards in (unseen(), older):
                cards = [c for c in cards if c["id"] not in have]
                if near:
                    cards = [c for c in cards if c["parent"] == near] or [c for c in cards if source and c["topic"] == source["topic"]]
                pool = pool or [c for c in cards if not topic or c["topic"] == topic]
            if not pool:
                break
            recent = [r["topic"] for r in rows("SELECT c.topic FROM views v JOIN cards c ON c.id = v.card ORDER BY v.served DESC, v.rowid DESC LIMIT 2")]
            card, why = taste.pick(pool, recent[::-1], rng)
            why["parts"] = [{"label": LABELS[k], "weight": w} for k, w in why["parts"].items()]
            why["learned_from"] = len(past)
            have.add(card["id"])
            view, served = uuid.uuid4().hex, time.time()
            db.execute("INSERT INTO views (id, card, served, why, model, place, feed) VALUES (?,?,?,?,?,?,?)",
                       (view, card["id"], served, json.dumps(why), MODEL_VERSION, *(("grid", None) if near else ("swipe", topic or ""))))
            picked.append({"view": view, "served": served, "why": why, "card": show_card(card)})
        restock()
        db.commit()
        return {"cards": picked}


def resume(topic=None):
    """The feed as you left it: recent cards with your reactions, and which one you were on."""
    with lock:
        found = rows("SELECT c.*, v.id AS view, v.why, v.served, v.visited, v.liked, v.opened, v.hidden, v.seconds FROM views v "
                     "JOIN cards c ON c.id = v.card WHERE v.place = 'swipe' AND v.feed = ? ORDER BY v.served DESC, v.rowid DESC LIMIT ?",
                     topic or "", REMEMBER)[::-1]
        at = max(range(len(found)), key=lambda i: found[i]["visited"] or 0, default=0)
        return {"at": at, "cards": [{"view": c["view"], "served": c["served"], "why": json.loads(c["why"]), "card": show_card(c), "seconds": c["seconds"],
                                     **{k: bool(c[k]) for k in ("liked", "opened", "hidden")}, "shown": c["visited"] is not None} for c in found]}


def here(body):
    """You landed on this card."""
    with lock:
        # Put it back if it was dropped at the same moment you swiped to it.
        card = db.execute("SELECT id FROM cards WHERE id = ?", (body["card"],)).fetchone()
        if not card:
            raise KeyError("card")
        db.execute("INSERT OR IGNORE INTO views (id, card, served, why, model, place, feed) VALUES (?,?,?,?,?,'swipe',?)",
                   (str(body["view"]), card["id"], float(body["served"]), json.dumps(body["why"]), MODEL_VERSION, body.get("topic") or ""))
        db.execute("UPDATE views SET visited = ? WHERE id = ?", (time.time(), str(body["view"])))
        db.commit()
        return {"ok": True}


def react(body):
    with lock:
        view = db.execute("SELECT * FROM views WHERE id = ?", (str(body["view"]),)).fetchone()
        if not view:
            raise KeyError("view")
        seconds = min(max(float(body.get("seconds", 0)), 0), 3600)
        db.execute("UPDATE views SET liked=?, opened=?, hidden=?, seconds=MAX(seconds,?), done=MAX(done,?) WHERE id=?",
                   (*(int(bool(body.get(k))) for k in ("liked", "opened", "hidden")), seconds, int(bool(body.get("done"))), view["id"]))
        if body.get("liked") and not db.execute("SELECT 1 FROM jobs WHERE card = ?", (view["card"],)).fetchone():
            order("more", view["card"])
        db.commit()
        return {"ok": True}


def lesson(card):
    with lock:
        found = db.execute("SELECT lesson FROM cards WHERE id = ?", (card,)).fetchone()
        job = db.execute("SELECT status, error FROM jobs WHERE card = ? ORDER BY id DESC", (card,)).fetchone()
        if found and found["lesson"]:
            return {"status": "ready", "lesson": json.loads(found["lesson"])}
        if job and job["status"] == "queued" and calls_today() >= DAILY_CALLS:
            return {"status": "failed", "error": "Today's limit for calling Claude is used up. This will run tomorrow."}
        return {"status": job["status"] if job else "none", "error": job["error"] if job else None}


def brain():
    with lock:
        past = history()
        failed = db.execute("SELECT error FROM jobs WHERE status = 'failed' ORDER BY finished DESC").fetchone()
        return {"weights": learned(past).summary(), "learned_from": len(past), "likes": sum(v["liked"] for v in past),
                "unseen": len(unseen()), "calls_today": calls_today(), "daily_calls": DAILY_CALLS,
                "error": failed["error"] if failed else None}


def liked():
    with lock:
        found = rows("SELECT c.*, v.id AS view, v.why FROM cards c JOIN views v ON v.card = c.id WHERE v.liked ORDER BY v.served DESC")
        return [{"view": c["view"], "why": json.loads(c["why"]), "card": show_card(c), "ready": bool(c["lesson"])} for c in found]


def retry():
    with lock:
        db.execute("UPDATE jobs SET status = 'queued', error = NULL WHERE status = 'failed'")
        db.commit()
    wake.set()
    return {"ok": True}


def work():
    """Run Claude jobs one at a time, in the background. Likes come before stock."""
    while True:
        with lock:
            job = None
            if calls_today() < DAILY_CALLS:
                job = db.execute("SELECT * FROM jobs WHERE status = 'queued' ORDER BY kind = 'stock', id").fetchone()
            if job:
                db.execute("UPDATE jobs SET status='running', started=? WHERE id=?", (time.time(), job["id"]))
                card = db.execute("SELECT * FROM cards WHERE id = ?", (job["card"],)).fetchone()
                hooks = [r["hook"] for r in rows("SELECT hook FROM cards ORDER BY id DESC LIMIT 200")]
                # Sampled the same way as the feed, so new stock leans to your taste but keeps some variety.
                taste = learned(history())
                topics = []
                for _ in range(BATCH):
                    drawn = rng.multivariate_normal(taste.weights, taste.covariance)
                    topics.append(max(writer.TOPICS, key=lambda t: drawn[list(LABELS).index(t)]))
                db.commit()
        if not job:
            wake.wait(60)
            wake.clear()
            continue
        status, error = "done", None
        try:
            if job["kind"] == "more":
                text, previews = writer.more_on(dict(card))
            else:
                text, previews = None, writer.fresh_batch(topics, hooks)
            with lock:
                if text:
                    db.execute("UPDATE cards SET lesson = ? WHERE id = ?", (json.dumps(text, ensure_ascii=False), card["id"]))
                add_cards(db, previews, parent=job["card"])
        except writer.WriterError as problem:
            status, error = "failed", str(problem)
        except Exception as problem:  # Keep the worker alive whatever happens.
            status, error = "failed", f"Unexpected problem: {problem!r}"[:200]
        with lock:
            db.execute("UPDATE jobs SET status=?, error=?, finished=? WHERE id=?", (status, error, time.time(), job["id"]))
            db.commit()


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", status=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind if kind.startswith("image/") else f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        # Refuse requests that reach this server under another site's name.
        return self.headers.get("Host", "").lower() in HOSTS

    def do_GET(self):
        path = self.path.split("/")
        if not self.local():
            self.reply({"error": "forbidden"}, status=403)
        elif self.path == "/":
            self.reply((HERE / "feed.html").read_bytes(), "text/html")
        elif self.path in APP_FILES:
            self.reply((HERE / "app" / self.path[1:]).read_bytes(), APP_FILES[self.path])
        elif self.path == "/brain":
            self.reply(brain())
        elif self.path == "/liked":
            self.reply(liked())
        elif len(path) == 3 and path[1] == "lesson" and path[2].isdigit():
            self.reply(lesson(int(path[2])))
        else:
            self.reply({"error": "not found"}, status=404)

    def do_POST(self):
        # Requiring JSON stops other websites from posting here through your browser.
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "forbidden"}, status=403)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/next":
                if body.get("topic") and body["topic"] not in TOPICS:
                    raise ValueError("topic")
                return self.reply(next_cards(body.get("n", 1), body.get("topic"), body.get("near"), body.get("drop") or (), body.get("have") or ()))
            if self.path == "/here":
                return self.reply(here(body))
            if self.path == "/feed":
                return self.reply(resume(body.get("topic")))
            if self.path == "/react":
                return self.reply(react(body))
            if self.path == "/retry":
                return self.reply(retry())
        except (KeyError, TypeError, ValueError, AttributeError):
            return self.reply({"error": "bad request"}, status=400)
        self.reply({"error": "not found"}, status=404)

    def log_message(self, *args):
        pass


HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
db = connect()

if __name__ == "__main__":
    threading.Thread(target=work, daemon=True).start()
    print(f"Feed: http://127.0.0.1:{PORT}", flush=True)
    phone = phone_address()
    if phone:
        HOSTS.add(phone)
        print(f"On your phone: https://{phone} (after running: tailscale serve --bg {PORT})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

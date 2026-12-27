"""Run: python test_feed.py. Uses a temporary database and a stand-in for Claude."""
import json
import os
import tempfile
import time

os.environ["FEED_DATA"] = tempfile.mkdtemp()

import server
import visuals
import writer
from model import Taste, reward

calls = []


def fake_ask(prompt, schema, *rest):
    if "checks" in schema["properties"]:  # The fact checker: rejects one card in every batch.
        cards = json.loads(prompt.split("<data>")[1].split("</data>")[0])
        return {"checks": [{"card": c["card"], "reason": "r", "ok": "-0 is here" not in c["hook"]} for c in cards]}
    calls.append(prompt)
    if len(calls) == 1:
        raise writer.WriterError("Claude isn't signed in. Run: claude auth login")
    n = len(calls)
    good = {"topic": "llms", "angle": "practical", "answer": "A long enough answer.",
            "visual": {"kind": "number", "big": "7", "label": "of something"}}
    reply = {"previews": [{**good, "hook": f"new hook number {n}-{i} is here?"} for i in range(12 if "lesson" not in schema["properties"] else 3)]
             + [{**good, "topic": "nonsense", "hook": "should be thrown away?"}]}
    if "lesson" in schema["properties"]:
        reply["lesson"] = {"title": "T", "steps": [{"text": "one", "visual": good["visual"]}, {"text": "two", "visual": {"kind": "bogus"}}],
                           "example": {"text": "E", "visual": good["visual"]}, "remember": "R"}
    return reply


def wait(check):
    for _ in range(100):
        if check():
            return
        time.sleep(0.05)
    raise AssertionError("timed out")


def next_card(**options):
    return (server.next_cards(1, **options)["cards"] or [{"card": None}])[0]


writer.ask = fake_ask
server.DAILY_CALLS = 60
server.threading.Thread(target=server.work, daemon=True).start()

assert writer.read_json('```json\n{"a": {"b": 1}}\n```') == {"a": {"b": 1}}

# Reactions become sensible numbers.
view = {"liked": 0, "opened": 0, "hidden": 0, "seconds": 5}
assert [reward({**view, **c}) for c in ({}, {"liked": 1}, {"opened": 1}, {"hidden": 1}, {"seconds": 1})] == [0, 1, .6, -1, -.3]

# Opening a small card and leaving at once cancels most of the open.
pin = {**view, "place": "grid", "opened": 1}
assert [reward({**pin, "seconds": n}) for n in (1, 5)] == [.1, .6]

# Pictures are rebuilt from known parts only, and anything we can't draw is dropped.
assert all(visuals.clean(row[4]) for row in server.STARTER)
assert visuals.clean({"kind": "number", "big": "5", "label": "x", "html": "<script>"}) == {"kind": "number", "big": "5", "label": "x"}
for bad in (None, [], "x", {}, {"kind": "nope"}, {"kind": "number", "big": "5" * 50, "label": "x"}, {"kind": "flow", "items": ["one"]},
            {"kind": "dots", "on": 5, "total": 3, "label": "x"}, {"kind": "bars", "items": [{"label": "a", "value": -1}, {"label": "b", "value": True}]},
            {"kind": "split", "left": "x"}, {"kind": "line", "values": [1, 1, 1, 1], "x": "a", "y": "b"}):
    assert visuals.clean(bad) is None, bad

# A liked topic scores above a hidden one.
card = lambda topic: {"topic": topic, "angle": "surprise", "parent": None}
taste = Taste([(card("vision"), 1.0), (card("security"), -1.0)] * 3)
assert taste.expected(card("vision")) > taste.expected(card("stats")) > taste.expected(card("security"))

# A like asks Claude for more. The first try fails like a signed-out login, then a retry works.
first = next_card(topic="llms")  # A fixed topic, so the topic checks below never touch this card.
server.react({"view": first["view"], "liked": True, "opened": True, "seconds": 4})
server.react({"view": first["view"], "liked": True, "opened": True, "seconds": 9, "done": True})  # Must not ask twice.
wait(lambda: server.lesson(first["card"]["id"])["status"] == "failed")
assert "signed in" in server.brain()["error"]
server.retry()
wait(lambda: server.lesson(first["card"]["id"])["status"] == "ready")
assert len(calls) == 2 and server.brain()["unseen"] == 39 + 2 and server.brain()["error"] is None

assert [(c["card"]["id"], c["ready"]) for c in server.liked()] == [(first["card"]["id"], True)]
made = server.lesson(first["card"]["id"])["lesson"]
assert made["steps"][0]["visual"]["big"] == "7" and made["steps"][1]["visual"] is None  # The bogus picture was dropped.

# "More like this" shows what Claude wrote for that card first, then the same topic.
near = server.next_cards(3, near=first["card"]["id"])["cards"]
assert [c["card"]["followup"] for c in near] == [True, True, False] and near[2]["card"]["topic"] == first["card"]["topic"]

# Small cards under "More like this" teach nothing and stay available until you open one.
learned, small = server.brain()["learned_from"], near[2]
assert small["card"]["id"] in {c["id"] for c in server.unseen()}
server.react({"view": small["view"], "done": True})
assert server.brain()["learned_from"] == learned
server.react({"view": small["view"], "opened": True, "seconds": 9, "done": True})
assert server.brain()["learned_from"] == learned + 1

assert {c["card"]["topic"] for c in server.next_cards(3, topic="stats")["cards"]} == {"stats"}
# A topic tab may show cards you just passed again, but never one already on the page.
for v in server.rows("SELECT v.id FROM views v JOIN cards c ON c.id = v.card WHERE c.topic = 'stats'"):
    server.react({"view": v["id"], "seconds": 5, "done": True})
stats = [c["card"]["id"] for c in server.next_cards(12, topic="stats")["cards"]]
assert len(stats) == len(set(stats)) == 4 and not server.next_cards(12, topic="stats", have=stats)["cards"]

# Reopening the app gives back the same cards, reactions and place, and changes nothing the model learned.
trio = [server.next_cards(1, topic="vision")["cards"][0] for _ in range(3)]
visit = lambda c: server.here({**c, "card": c["card"]["id"], "topic": "vision"})
visit(trio[0]); server.react({"view": trio[0]["view"], "opened": True, "seconds": 12, "done": True}); visit(trio[1])
before = server.brain()
for _ in range(3):
    again = server.resume("vision")
    assert [c["view"] for c in again["cards"]] == [c["view"] for c in trio] and again["at"] == 1
    assert [c["shown"] for c in again["cards"]] == [True, True, False] and again["cards"][0]["opened"] and again["cards"][0]["seconds"] == 12
assert server.brain() == before
server.next_cards(1, topic="vision", drop=[c["view"] for c in trio])  # Only the card never landed on may be replaced.
assert [c["view"] for c in server.resume("vision")["cards"]][:2] == [c["view"] for c in trio[:2]] and trio[2]["view"] not in str(server.resume("vision"))
visit(trio[2])  # Swiped to it just as it was replaced: it comes back, in its old place.
assert [c["view"] for c in server.resume("vision")["cards"]][:3] == [c["view"] for c in trio] and server.resume("vision")["at"] == 2

# Dropping the waiting card frees it, and never erases a card you reacted to.
waiting = next_card()
before = server.brain()["unseen"]
next_card(drop=[waiting["view"]])
assert server.brain()["unseen"] == before
next_card(drop=[first["view"]])
assert server.brain()["likes"] == 1

# Never repeats a card or shows three of one topic in a row, and restocks before running dry.
seen, topics = set(), []
for _ in range(90):
    if server.brain()["unseen"] < server.LOW_STOCK:
        time.sleep(0.05)
    got = next_card()
    if not got["card"]:
        break
    assert got["card"]["id"] not in seen
    seen.add(got["card"]["id"])
    topics.append(got["card"]["topic"])
    server.react({"view": got["view"], "seconds": 3, "done": True})
assert not any("-0 is here" in r["hook"] for r in server.rows("SELECT hook FROM cards"))  # Rejected cards never get in.
assert len(seen) >= 80, len(seen)
mixed = topics[:20]
assert not any(a == b == c for a, b, c in zip(mixed, mixed[1:], mixed[2:]))

# Cards you passed come back later, but not ones you liked, and not more than three times.
assert not server.passed_before()
with server.lock:
    server.db.execute("UPDATE views SET served = served - 3600")
back = {c["id"] for c in server.passed_before()}
assert back and first["card"]["id"] not in back
with server.lock:
    for i in range(2):
        server.db.execute("INSERT INTO views (id, card, served, done) SELECT ? || card, card, 1, 1 FROM views WHERE card IN (%s) GROUP BY card" % ",".join(map(str, back)), (f"x{i}",))
assert not server.passed_before()

# An older database gains the new columns and pictures without losing history.
server.DATA = server.Path(tempfile.mkdtemp())
old = server.sqlite3.connect(server.DATA / "feed.db")
old.executescript(server.TABLES)
old.execute("INSERT INTO cards (topic, angle, hook, answer) VALUES (?,?,?,?)", server.STARTER[0][:4])
old.execute("INSERT INTO views (id, card, liked) VALUES ('old', 1, 1)")
old.commit()
fixed = server.connect()
assert fixed.execute("SELECT place FROM views WHERE liked").fetchone()[0] == "swipe" and "flow" in fixed.execute("SELECT visual FROM cards").fetchone()[0]

# Without Tailscale, only this computer's own names are allowed in.
assert server.HOSTS == {"127.0.0.1:8330", "localhost:8330"}

# The daily limit holds.
server.DAILY_CALLS = server.calls_today()
made = len(calls)
with server.lock:
    server.db.execute("DELETE FROM jobs WHERE status = 'queued'")
    server.order("more", 1)
    server.db.commit()
time.sleep(0.3)
assert len(calls) == made
print(f"All checks passed. {len(seen)} cards shown, {len(calls)} stand-in Claude calls.")

"""Check cards written by Claude and save them for the marking page.

Each card is drafts/ID.json, with an optional visual in drafts/ID.html.
Usage: python add_cards.py
"""
import json
from pathlib import Path

from generate_cards import SCHEMA, check_quotes

HERE = Path(__file__).parent
OUT = HERE / "data" / "cards-claude"


def add(path, articles):
    card = json.loads(path.read_text(encoding="utf-8"))
    missing = [k for k in SCHEMA["required"] if k not in card]
    if missing or not 2 <= len(card["steps"]) <= 5:
        raise ValueError(f"missing {missing} or wrong number of steps")
    article = articles[path.stem]
    source = json.loads((HERE / "data" / "articles" / path.name).read_text(encoding="utf-8"))
    check_quotes(card, source["passages"])
    card.update({k: article[k] for k in ("id", "kind", "source", "date", "url")})
    card.update(title=source["title"], share_read=1)
    visual = path.with_suffix(".html")
    if visual.exists():
        card["visual"] = visual.read_text(encoding="utf-8")
    (OUT / path.name).write_text(json.dumps(card, indent=1, ensure_ascii=False), encoding="utf-8")
    bad = [s["quote"] for s in card["steps"] if not s["verified"]]
    print(f"{path.stem:26} quotes {len(card['steps']) - len(bad)}/{len(card['steps'])}  visual {'visual' in card}", *bad, sep="\n   " if bad else "")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    known = {a["id"]: a for a in json.loads((HERE / "articles.json").read_text(encoding="utf-8"))}
    for draft in sorted((HERE / "drafts").glob("*.json")):
        try:
            add(draft, known)
        except (KeyError, ValueError, OSError) as error:
            print(f"{draft.stem:26} FAILED: {error!r}")

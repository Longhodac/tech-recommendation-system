"""Small pictures for cards and lessons.

Claude never writes page code. It picks one of these kinds and fills in the words and numbers,
and feed.html draws it. That keeps every picture readable, on style and safe.
"""

GUIDE = """A visual is a small picture drawn from data. It must show exactly what its text says, not something
related or decorative. Use line only when the text describes that quantity changing. Kinds:
- {"kind":"flow","items":["Pick a tool","Run it","Read result"],"loop":true} 2 to 4 stages in order; loop only if it repeats
- {"kind":"bars","items":[{"label":"16-bit","value":14,"show":"14 GB"},{"label":"4-bit","value":3.5,"show":"3.5 GB"}]} compare 2 to 4 amounts in the same unit
- {"kind":"number","big":"36%","label":"chance all 20 steps work"} one striking figure
- {"kind":"dots","on":23,"total":60,"label":"23 of 60 switched off"} a share of a group, total at most 100
- {"kind":"words","items":[{"text":"river","strength":0.9},{"text":"the","strength":0.1}],"label":"What 'bank' looks at"} 2 to 8 words or pieces, darker means more important
- {"kind":"funnel","items":[{"label":"All posts","show":"millions"},{"label":"Shown","show":"10"}]} 2 to 4 stages, each smaller than the last
- {"kind":"split","left":{"title":"CPU","text":"A few strong cores"},"right":{"title":"GPU","text":"Thousands of simple ones"}} two things side by side
- {"kind":"timeline","items":[{"when":"1966","text":"ELIZA chats"},{"when":"2017","text":"Transformers"}]} 2 to 4 moments
- {"kind":"line","values":[9,5,3,2,1.6],"x":"Training steps","y":"Error"} the shape of a change, 4 to 12 points
Keep words in a visual very short: labels at most 3 words, text at most 7 words.
Add "example":true whenever its numbers or strengths are made up to illustrate, and leave it out when they are real."""

SCHEMA = {"type": "object", "properties": {"kind": {"enum": [
    "flow", "bars", "number", "dots", "words", "funnel", "split", "timeline", "line"]}}, "required": ["kind"]}


def text(value, limit):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError("not text")
    value = str(value).strip()
    if not 0 < len(value) <= limit:
        raise ValueError("missing or too long")
    return value


def number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError("bad number")
    return value


def several(items, fewest, most):
    if not isinstance(items, list) or not fewest <= len(items) <= most:
        raise ValueError("wrong number of items")
    return items


def build(v):
    kind, items = v["kind"], v.get("items")
    if kind == "flow":
        return {"items": [text(i, 32) for i in several(items, 2, 4)], "loop": v.get("loop") is True}
    if kind == "bars":
        bars = [{"label": text(i["label"], 30), "value": number(i["value"], 0, 1e15), "show": text(i.get("show", i["value"]), 18)}
                for i in several(items, 2, 4)]
        if not any(b["value"] for b in bars):
            raise ValueError("nothing to compare")
        return {"items": bars}
    if kind == "number":
        return {"big": text(v["big"], 10), "label": text(v["label"], 70)}
    if kind == "dots":
        total = int(number(v["total"], 2, 100))
        return {"on": int(number(v["on"], 0, total)), "total": total, "label": text(v["label"], 60)}
    if kind == "words":
        return {"items": [{"text": text(i["text"], 18), "strength": number(i["strength"], 0, 1)} for i in several(items, 2, 8)],
                "label": text(v["label"], 60)}
    if kind == "funnel":
        return {"items": [{"label": text(i["label"], 30), "show": text(i["show"], 18)} for i in several(items, 2, 4)]}
    if kind == "split":
        return {side: {"title": text(v[side]["title"], 24), "text": text(v[side]["text"], 70)} for side in ("left", "right")}
    if kind == "timeline":
        return {"items": [{"when": text(i["when"], 12), "text": text(i["text"], 60)} for i in several(items, 2, 4)]}
    if kind == "line":
        values = [number(i, -1e12, 1e12) for i in several(v["values"], 4, 12)]
        if min(values) == max(values):
            raise ValueError("flat line")
        return {"values": values, "x": text(v["x"], 26), "y": text(v["y"], 26)}
    raise ValueError("unknown kind")


def clean(visual):
    """Return only the parts we know how to draw, or None if anything is missing or too long."""
    try:
        return {"kind": visual["kind"], **build(visual), **({"example": True} if visual.get("example") is True else {})}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None

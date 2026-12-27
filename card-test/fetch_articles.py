"""Download the test articles and split each into numbered passages."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from bs4 import BeautifulSoup

HERE = Path(__file__).parent
OUT = HERE / "data" / "articles"
NOISE = "script,style,noscript,svg,nav,footer,header,aside,form,button,.ltx_bibliography,.ltx_appendix"
END = re.compile(r"(newsletters|latest in .*|other posts of interest|citation|references|related|topics|labels:.*)", re.I)
BODIES = [".entry-content", ".blog-content", ".post-content", "article", "main", "body"]


def clean(node):
    return re.sub(r"\s+", " ", node.get_text(" ")).strip()


def passages(soup):
    """Return paragraph-sized passages, joining very short neighbours."""
    best = []
    for selector in BODIES:
        for body in soup.select(selector):
            blocks = []
            for node in body.select("p,li,h2,h3,pre,blockquote,table"):
                if node.find_parent(["li", "pre", "blockquote", "table"]):
                    continue
                text = clean(node)
                if text and text not in blocks:
                    blocks.append(text)
            if sum(map(len, blocks)) > sum(map(len, best)):
                best = blocks
        if sum(map(len, best)) > 1500:
            break
    merged = []
    for text in best:
        # Everything after these headings is site furniture, not the article.
        if END.fullmatch(text) and sum(map(len, merged)) > 1000:
            break
        if merged and len(merged[-1]) < 300:
            merged[-1] += "\n" + text
        else:
            merged.append(text)
    return merged


def fetch(article):
    response = requests.get(article["url"], timeout=25, headers={"User-Agent": "Mozilla/5.0 card-test"})
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "lxml")
    title = soup.find("meta", property="og:title")
    title = title["content"] if title else clean(soup.title)
    for math in soup.select("math"):
        math.replace_with(math.get("alttext") or clean(math))
    for node in soup.select(NOISE):
        node.decompose()
    result = {**article, "title": title, "passages": passages(soup)}
    (OUT / f"{article['id']}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        for a in pool.map(fetch, json.loads((HERE / "articles.json").read_text(encoding="utf-8"))):
            words = sum(len(p.split()) for p in a["passages"])
            print(f"{a['id']:26} {len(a['passages']):4} passages {words:6} words  {a['title'][:70]}")

# Card test

Can a local model write AI news cards that teach how something works? Ten real articles go in, ten cards come out, and Long marks each one.

**Pass:** at least 7 marked "I learned something" and none marked "Wrong".

Needs Python and [Ollama](https://ollama.com) running with `gemma4:12b-it-qat` downloaded.

```powershell
pip install -r requirements.txt
python fetch_articles.py
python generate_cards.py
python review.py
```

Then open http://127.0.0.1:8321. Marks are saved in `data/marks.json`.

- To try another model: `python generate_cards.py --force --model NAME`. This replaces the cards, so copy `data` first if you want to compare.
- "Show evidence" means every sentence of the quote was found word for word in the article, close together. It doesn't prove the card read the quote correctly.
- `data/articles` holds copies of other people's articles. Keep it out of any public repo.

## Claude's cards

Claude writes each card as `drafts/ID.json`, with an optional interactive visual in `drafts/ID.html`. Check, save and view them with:

```powershell
python add_cards.py
python review.py claude
```

Then open http://127.0.0.1:8322. Visuals run in a sandboxed frame with no network access.

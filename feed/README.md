# How the feed works

Setup steps are in the [main README](../README.md). This page covers phone use, the model and the code.

## Use it on your phone

Your phone connects to this computer through [Tailscale](https://tailscale.com), a private network for your own devices.

1. Install Tailscale on this computer and your phone, and sign in to the same account on both.
2. Start the feed with `python start.py` or `/did-you-know:start`. If it was already running, restart it so it learns your private address.
3. In another terminal, run `tailscale serve --bg 8330`. The first time, it may ask you to turn on HTTPS in your browser. You only need to do this step once.
4. On your phone, open the `https://` address the feed printed when it started.
5. On an iPhone, use Safari: Share, then Add to Home Screen. On Android, use Chrome: open the menu, then Add to Home screen or Install app.

This computer must be awake with the feed running. Don't use `tailscale funnel`: it would open the feed, and your Claude plan, to the whole internet.

## How it learns

1. The app describes each card by its topic, its style, and whether Claude wrote it because you liked another card.
2. It turns what you do into a number. A like is +1, "Tell me" is +0.6, and "Not for me" is -1. Swiping past is 0, or +0.15 if you stayed between 8 and 60 seconds. Swiping past in under 2 seconds is -0.3.
3. The model learns a weight for each topic and style, and how unsure it is of that weight. It adds up a card's weights to predict your reaction.
4. To pick a card, it draws random weights from its beliefs and takes the top scorer. When it is sure, you get what you like. When it is unsure, it tries something. This is Thompson sampling, a kind of contextual bandit.

Only cards you land on count. Switching tabs or closing the app changes nothing, and you come back to the same card. After you react, the app picks the cards you haven't reached yet again.

"More like this" under an open card shows small cards. Those count only if you open one, and leaving within 3 seconds is worth +0.1.

`python simulate.py` compares this model with two simpler ones on 60 made-up people:

| Method | Likes in the last 20 of 100 swipes | Loved topics found, of 3 |
| --- | --- | --- |
| Random cards | 28% | 2.8 |
| Always the best guess | 48% | 0.6 |
| This model | 64% | 2.8 |

These results are simulated. Always showing the best guess gets stuck on the first thing you like, so the model keeps exploring.

## Files

| File | What it does |
| --- | --- |
| `model.py` | The recommender. Start here to learn how it works |
| `server.py` | The API, the database and the background worker that calls Claude |
| `start.py` | One-step setup, then runs the feed |
| `skills/`, `.claude-plugin/` | The Claude Code plugin |
| `writer.py` | The instructions given to Claude, and checks on what comes back |
| `visuals.py` | The nine kinds of picture Claude can choose from, and checks on them |
| `starter.py` | The first 40 cards |
| `feed.html` | The swipe feed, open cards and lessons, and the code that draws the pictures |
| `app/` | The phone icon, install details and offline page |
| `test_feed.py` | Automated tests, with a stand-in for Claude |

## How cards get written

- When fewer than 15 new cards are left, the app orders 12 more, leaning toward your taste. If it runs out, cards you swiped past can come back.
- Claude picks one of nine kinds of picture and fills in the words and numbers. The app draws it, so Claude never writes code that runs on the page.
- A second Claude call checks every card and lesson and drops what it finds wrong. It uses no sources, so errors can still get through.

`start.py` and the plugin keep your history in `.did-you-know/feed.db` in your home folder. If you run `server.py` directly, it uses `feed/data/feed.db` instead. Delete the file to start over.

# Did you know

A swipe feed of short tech facts that learns what you like. Each card has a picture and one "Did you know" question. When you like a card, Claude writes you a short illustrated lesson and up to three related cards.

It runs on your own computer and calls Claude through your own account. There is no server to sign up for.

<img src="docs/feed.png" width="300" alt="A card asking why an agent that is right 95% of the time can still fail most jobs, with a bar chart and Like, Not for me and Why this buttons">

## Set it up with your own Claude

You need [Python](https://www.python.org/downloads/) 3.9 or newer and a Claude account that can use Claude Code. The feed still works without Claude, but you only get the 40 cards that come with it.

### 1. Install Claude Code and sign in

Follow the [install guide](https://code.claude.com/docs/en/setup), then run:

```
claude auth login
claude auth status
```

The second command should show `"loggedIn": true`. The app never sees your password. It runs the `claude` command, which uses the login saved on your computer.

### 2. Start the feed

You can do this from a terminal or from inside Claude Code.

From a terminal:

```
git clone https://github.com/Longhodac/tech-recommendation-system.git
cd tech-recommendation-system/feed
python start.py
```

On a Mac or Linux, use `python3` if `python` isn't found. The script downloads numpy if you don't have it, checks your Claude login and opens http://127.0.0.1:8330. Press Ctrl+C to stop it.

From Claude Code, install it as a plugin:

```
claude plugin marketplace add Longhodac/tech-recommendation-system
claude plugin install did-you-know@tech-recommendation-system
```

Open Claude Code and type `/did-you-know:start`. The feed stops when you close that session.

### 3. Check that Claude is connected

Like a card, then tap "See lesson". The lesson usually takes 20 to 30 seconds. If Claude isn't signed in, the app shows the error there with a "Try again" button.

To use it on your phone, follow the [phone steps](feed/README.md#use-it-on-your-phone).

## What it uses from your Claude plan

Swiping makes no Claude calls. A like makes two, one to write the lesson and one to check its facts. The app also makes two calls to order 12 more cards when fewer than 15 new ones are left.

It stops at about 25 calls a day and keeps 10 of them for your likes. To change that, edit `DAILY_CALLS` in `feed/server.py`. If you signed in with an API account instead of a subscription, these calls cost money.

## What it learns

The app turns each reaction into a number, such as +1 for a like and -1 for "Not for me". A small model uses those numbers to pick your next cards. "Why this?" on a card shows how it was chosen, and "Your taste" shows everything the model has learned.

[feed/README.md](feed/README.md) explains the model and compares it with simpler ones on simulated users.

Your history stays in `.did-you-know` in your home folder. The app sends Claude the text of cards you like, and the text of existing cards so it doesn't repeat them.

## Known limits

- Claude writes from memory. A second Claude call rejects cards it finds wrong, but some errors get through. In one batch, 2 of the 10 cards that passed still made unsupported claims.
- Each copy of the app is for one person. It has no accounts or password, so don't put it on the public internet.
- I have only tested it on Windows.

## What's in this repository

| Folder or file | What it is |
| --- | --- |
| `feed/` | The app |
| `card-test/` | An experiment that turns real articles into cards with quotes you can check |
| `PLAN.md` | Where the project is heading, including parts that aren't built |

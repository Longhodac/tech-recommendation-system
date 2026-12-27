---
description: Set up and start the "Did you know" learning feed on this computer. Use when the user wants to install, set up, open or run the Did you know feed.
---

# Start the Did you know feed

1. Run this in the background, because it keeps running for as long as the feed is open. Use `python3` if `python` is missing or older than 3.9:

   ```
   python "${CLAUDE_PLUGIN_ROOT}/start.py"
   ```

   The first run may download numpy, the only package it needs, into `~/.did-you-know`. It then opens the feed in the browser.

2. Read its output until it prints `Ready:` or an error.
   - **Python is missing or too old:** ask the user before installing it, or point them to https://www.python.org/downloads/.
   - **"Claude isn't signed in":** the feed still works with its 40 starter cards. Ask the user to run `claude auth login` themselves, then press "Try again" in the feed if it shows an error. Never ask for their password or a key.
   - **The port is taken by another program:** set the `FEED_PORT` environment variable to a free port, such as 8331, and run it again.

3. Tell the user, briefly:
   - The address it printed, and that the feed stops when this Claude Code session closes. They can run `/did-you-know:start` again at any time.
   - Swiping is free. Likes and restocking call Claude through their own plan, up to about 25 calls a day.
   - What it learns stays in `~/.did-you-know/feed.db`. Deleting that file starts over.

Don't change the app's files or sign in on the user's behalf.

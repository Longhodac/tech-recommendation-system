# Project plan

This is the plan, including parts that aren't built yet. [README.md](README.md) covers what works today.

**Project 1 of 3 · Long HoDac**

**User problem** — What should I read or learn next?

**Engineering focus** — Full-stack development, retrieval and ranking

Build a mobile web app you can open between classes to catch up on technology or learn a topic one swipe at a time. Each card answers one question, links to its source, and offers a way to practice or go deeper.

This project owns the app itself: the feed, article ingestion, the database and the main API.

## Version 1: a feed that learns what you like

Version 1 is for one user, Long. Between classes, it teaches you something new one swipe at a time and catches you up on AI news, at your level.

- **Content** — AI model releases, papers and lab blogs, plus at most 2 industry stories a day. These become full, sourced cards.
- **Feed** — Endless "Did you know…" previews. [A model learns from every like, skip and pause](feed/README.md), and a like asks Claude for a lesson and more previews.
- **Level** — Assume training, embeddings and transformers. Explain anything more specialised.
- **Technical cards** — Teach the mechanism step by step. If the source doesn't explain it, the card says so.
- **Industry cards** — Short: what happened and why it matters.
- **Evidence** — Each key claim opens the source passage behind it.
- **Writing** — Claude writes the cards ahead of time through Long's own subscription. A local model is the backup.
- **Visuals** — A technical card can include a small interactive picture of the mechanism. It runs in a sandboxed frame, and made-up numbers are labelled.
- **Actions** — Swipe, save, open the source, and mark a card "too shallow" or "wrong".
- **Not included** — Accounts and onboarding.

The biggest risk is shallow or wrong cards, so [the card test](card-test/README.md) comes before any app code. It passes if at least 7 of 10 cards teach Long something and none are wrong.

## Full vision

The rest of this plan describes where the app is heading. The build order below says when each part arrives.

- **Discover** shows recent releases, papers and engineering posts for topics you follow. Each card explains what changed, why it matters and when it was published.
- **Learn** follows a topic you choose. Short explanations lead into quizzes. A wrong answer brings up a worked example and a chance to retry. A correct answer unlocks the next concept.
- **Saved** keeps cards available offline and exports Markdown notes with source links to Obsidian.

### Example session

You follow machine learning and select “Learn how recommendations work.” The first card asks why a feed needs two models.

> **Why retrieve first and rank second?**
>
> Imagine a library with 10,000 articles. A fast search finds 100 promising articles. A more expensive model can now compare just those 100 using details like your reading history and the article’s difficulty.
>
> **Quick check** — If the search misses the best article, can the ranker put it first?
>
> **Answer** — No. The ranker only sees the shortlist. That’s why we measure retrieval and ranking separately.
>
> [Read about multi-stage recommendations at Instagram](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/)

If you miss the question, the app shows a smaller example with five articles. If you get it right, the next card introduces Recall@10. A later quiz checks what you remember.

## Shared foundations

**Shared ingestion.** Start with two feeds you already read. Store the canonical URL, title, publication time, fetch time, topic, content hash and permitted excerpts. Use Hacker News for discovery and link back to primary sources. Skip unchanged documents, retain source versions and invalidate generated cards when their evidence changes.

**The critical path.** The feed returns prepared cards immediately. A background worker generates likely next lessons. Only an uncached question needs live inference. If the GPU is offline, saved cards, source links and prepared quizzes still work.

**Stack** — Next.js App Router, React, TypeScript, Tailwind CSS, TanStack Query, FastAPI, PostgreSQL, PyTorch, FAISS and XGBoost.

## Build

1. Create a mobile-first progressive web app with one card per screen. Use CSS Scroll Snap for swiping, Intersection Observer for visible time and TanStack Query for cursor pagination and prefetching.
2. Ask new users for topics and experience level. Start with topic matching, freshness and a penalty for repeated stories. Keep a small number of slots for exploring unfamiliar topics.
3. Record impressions, skips, saves, source opens and quiz attempts. Log the displayed position and model version. Treat reading time as an ambiguous signal. A long pause can mean confusion.
4. Train a PyTorch two-tower model with contrastive learning. One tower encodes user interests and recent activity. The other encodes each article. Index article embeddings in FAISS to retrieve candidates.
5. Rerank candidates with XGBoost using topic affinity, freshness, difficulty and past interactions. Update the user profile after each interaction and retrain periodically.
6. Cache saved cards in IndexedDB and the app shell with a service worker. Test swiping, offline reading and reconnects with Playwright.

## Evaluate

Compare against a newest-first feed filtered by followed topics. Split interactions chronologically so training cannot use future behavior. If the app has little traffic, use [MIND](https://msnews.github.io/) as a separate news recommendation benchmark. Report its results separately from real app usage.

| Metric | What it tells you |
| --- | --- |
| Recall@10 | How many relevant items appear in the first ten candidates? |
| NDCG@10 | Do the most useful items appear near the top of the final feed? |
| Topic and source diversity | Is the feed repeating the same subjects or publishers? |
| Delayed quiz accuracy | Do users remember concepts when tested again later? |

**Demo milestone** — Show two profiles receiving different feeds from the same articles. Save a topic, refresh the feed and explain why the rankings changed.

## How it connects to the other projects

- [Project 2: Fine-Tuned LLM for Adaptive Learning](https://github.com/Longhodac/adaptive-learning-llm)
- [Project 3: GPU-Accelerated LLM Inference Engine](https://github.com/Longhodac/llm-inference-engine)

~~~text
Official docs, GitHub releases, arXiv, blogs and RSS
                      |
          Ingest, deduplicate and version
                      |
           PostgreSQL + source passages
                /                 \
        Project 1              Project 2
     Retrieve and rank       Train lesson model
             |                     |
             |                 Project 3
             |              Serve lesson model
             |                     |
             +---- FastAPI + cached cards
                         |
                 Next.js mobile app
                         |
              Saves, skips, quiz results
                         |
              Ranking and difficulty updates
~~~

**Needs** — Generated lessons from Project 2, served through Project 3.

**Provides** — Source passages and quiz results for Project 2. The ranked shortlist for Project 3, which uses it to decide which lessons to prepare.

**Starting on its own** — Version 1 uses cards written by Claude until Project 2 is ready. Nothing here needs a GPU model to be running.

## API

| Endpoint | Responsibility |
| --- | --- |
| GET /feed?mode=discover&cursor=… | Return ranked cards, source links and the next cursor |
| POST /events | Record impressions and feedback with an event ID to prevent duplicates |
| POST /quiz/attempts | Grade an answer and select a follow-up |

## Build order

- [ ] **Card test** — Turn 10 real articles into cards with Claude and mark each one. Fix the instructions until it passes.
- [ ] **Learning feed** — Swipe previews that train a contextual bandit. [A first version works](feed/README.md). Use it daily and tune the rewards.
- [ ] **Version 1** — Bring the sourced news cards and visuals into the feed.
- [ ] **Quizzes** — Add quick checks on cards you've read.
- [ ] **Offline** — Add offline saves and Obsidian export.
- [ ] **Better ranking** — Describe cards with text embeddings instead of topic labels, and add freshness.
- [ ] **ML benchmark** — Build the offline evaluation set, then train the two-tower model and XGBoost ranker on MIND. Report results separately from the app.
- [ ] **Portfolio** — Record one end-to-end demo. Publish a reproducible benchmark, limitations and one experiment that failed for each project.

## Budget

Start locally with one repository, a single API and PostgreSQL. Use prepared cards while developing the UI. Run training and GPU benchmarks in short sessions on available hardware or an approved university GPU allocation. Hosted notebooks may have usage limits. Continuous GPU hosting is optional and may cost money.

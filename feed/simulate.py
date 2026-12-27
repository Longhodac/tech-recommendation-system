"""Does the model really learn? Test it on made-up people with known tastes.

Usage: python simulate.py
These results are simulated. They show the learning works, not that real people like the feed.
"""
import numpy as np

from model import ANGLES, TOPICS, Taste

PEOPLE, SWIPES = 60, 100


def run(rng, policy):
    loved = rng.choice(list(TOPICS), 3, replace=False)
    angle = rng.choice(list(ANGLES))
    history, recent, likes = [], [], []
    for _ in range(SWIPES):
        cards = [{"topic": t, "angle": a, "parent": None} for t in TOPICS for a in ANGLES]
        if policy == "random":
            card = cards[rng.integers(len(cards))]
        else:
            taste = Taste(history)
            if policy == "greedy":
                card = max(cards, key=lambda c: taste.expected(c) + rng.random() * 1e-6)
            else:
                card, _ = taste.pick(cards, recent, rng)
        chance = 0.08 + 0.5 * (card["topic"] in loved) + 0.2 * (card["angle"] == angle)
        liked = rng.random() < chance
        history.append((card, 1.0 if liked else rng.choice([-0.3, 0.0])))
        recent.append(card["topic"])
        likes.append(liked)
    found = len({c["topic"] for c, r in history[-40:] if r == 1.0} & set(loved))
    return likes, found


if __name__ == "__main__":
    print(f"Simulated: {PEOPLE} made-up people, {SWIPES} swipes each, 3 loved topics out of {len(TOPICS)}\n")
    print("policy     likes in first 20   likes in last 20   loved topics found")
    for policy in ("random", "greedy", "bandit"):
        results = [run(np.random.default_rng(seed), policy) for seed in range(PEOPLE)]
        likes = np.array([r[0] for r in results])
        print(f"{policy:10} {likes[:, :20].mean():16.0%} {likes[:, -20:].mean():18.0%} {np.mean([r[1] for r in results]):16.1f} of 3")

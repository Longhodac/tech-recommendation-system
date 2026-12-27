"""The recommender: a contextual bandit that learns one person's taste.

1. Every card becomes a list of 0/1 features (its topic, its angle, ...).
2. The model keeps a weight for each feature, and how unsure it is of it.
3. A card's score is the sum of its features' weights.
4. To pick a card, it draws random weights from its beliefs and takes the top
   scorer. Sure beliefs barely move, unsure ones move a lot, so it mostly shows
   what you like while still testing what it doesn't know (Thompson sampling).

The maths is Bayesian linear regression, which has an exact answer, so the model
is retrained from your whole history on every pick.
"""
import numpy as np

TOPICS = {
    "llms": "Language models", "training": "Training AI", "recsys": "Recommenders",
    "vision": "Images and vision", "hardware": "Chips and GPUs", "agents": "AI agents",
    "algorithms": "Algorithms", "internet": "The internet", "security": "Security",
    "stats": "Statistics",
}
ANGLES = {"mechanism": "How it works", "surprise": "Surprising", "history": "The story", "practical": "Useful"}
FEATURES = ["base"] + list(TOPICS) + list(ANGLES) + ["followup"]
LABELS = {"base": "Your average card", **TOPICS, **ANGLES, "followup": "More of what you liked"}

PRIOR_SD = 0.5   # How far a weight could plausibly be from its starting guess.
NOISE_SD = 0.5   # How much one reaction varies for reasons unrelated to the card.
FOLLOWUP_START = 0.3  # You asked for more, so assume follow-ups start out welcome.


def features(card):
    x = np.zeros(len(FEATURES))
    for name in ("base", card["topic"], card["angle"]):
        x[FEATURES.index(name)] = 1
    if card["parent"]:
        x[FEATURES.index("followup")] = 1
    return x


def reward(view):
    """Turn what you did into one number. These values are guesses worth tuning."""
    if view["hidden"]:
        return -1.0
    if view["liked"]:
        return 1.0
    if view["opened"]:
        # Opened one from "More like this" and left at once: the cover was better than the card.
        return 0.1 if view.get("place") == "grid" and view["seconds"] < 3 else 0.6
    if view["seconds"] < 2:
        return -0.3
    # Lingering is a weak hint: it can also mean confusion or a distraction.
    return 0.15 if 8 <= view["seconds"] <= 60 else 0.0


class Taste:
    def __init__(self, history=()):
        """history: (card, reward) pairs."""
        start = np.zeros(len(FEATURES))
        start[FEATURES.index("followup")] = FOLLOWUP_START
        precision = np.eye(len(FEATURES)) / PRIOR_SD**2
        target = precision @ start
        for card, value in history:
            x = features(card)
            precision += np.outer(x, x) / NOISE_SD**2
            target += x * value / NOISE_SD**2
        self.covariance = np.linalg.inv(precision)
        self.weights = self.covariance @ target

    def expected(self, card):
        return float(features(card) @ self.weights)

    def pick(self, cards, recent_topics, rng):
        """Choose a card and explain the choice."""
        fresh = cards
        if len(recent_topics) >= 2 and recent_topics[-1] == recent_topics[-2]:
            # Never three of one topic in a row, or the feed becomes a bubble.
            fresh = [c for c in cards if c["topic"] != recent_topics[-1]] or cards
        x = np.array([features(c) for c in fresh])
        drawn = x @ rng.multivariate_normal(self.weights, self.covariance)
        expected = x @ self.weights
        best = int(np.argmax(drawn))
        parts = {n: float(w) for n, w, on in zip(FEATURES, self.weights, x[best]) if on}
        return fresh[best], {
            "expected": float(expected[best]),
            "unsure": float(np.sqrt(x[best] @ self.covariance @ x[best])),
            "rank": int((expected > expected[best] + 1e-9).sum()) + 1,
            "choices": len(fresh),
            "parts": parts,
        }

    def summary(self):
        sd = np.sqrt(np.diag(self.covariance))
        return [{"name": n, "label": LABELS[n], "weight": float(w), "unsure": float(s),
                 "group": "topic" if n in TOPICS else "angle" if n in ANGLES else "other"}
                for n, w, s in zip(FEATURES, self.weights, sd)]

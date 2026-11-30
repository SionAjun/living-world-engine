"""McFadden Nested-GEV Discrete Choice, Online Bandit Utility Adaptation & Fréchet Heavy-Tail Black Swans."""
from __future__ import annotations

import math
from typing import Any

import numpy as np


class MultiAgentGEVSelector:
    """Vectorized Nested-Logit GEV discrete choice model (McFadden 1978).

    Groups correlated strategic actions into nests with dissimilarity parameters
    ``mu_k in (0, 1]`` to relax the rigid Independence of Irrelevant Alternatives
    (IIA) assumption while remaining strictly deterministic under a seeded RNG.
    """

    def __init__(self, nests: dict[str, list[str]], nest_mu: dict[str, float] | None = None) -> None:
        self.nests = {k: list(v) for k, v in nests.items() if v}
        self.nest_mu = {k: max(0.25, min(1.0, float((nest_mu or {}).get(k, 0.65)))) for k in self.nests}
        self.action_to_nest = {act: nk for nk, acts in self.nests.items() for act in acts}

    def choice_probabilities(self, utilities: dict[str, float], temperature: float = 1.0) -> dict[str, float]:
        """Compute exact closed-form Nested-Logit probabilities summing to 1.0."""
        temp = max(0.15, float(temperature))
        inclusive_vals: dict[str, float] = {}
        cond_probs: dict[str, dict[str, float]] = {}

        for nk, acts in self.nests.items():
            mu = self.nest_mu[nk]
            scaled = np.array([float(utilities.get(a, 0.0)) / (temp * mu) for a in acts], dtype=np.float64)
            m = float(np.max(scaled))
            exps = np.exp(scaled - m)
            denom = float(np.sum(exps))
            cond_probs[nk] = {a: float(e / denom) for a, e in zip(acts, exps)}
            inclusive_vals[nk] = mu * (m + math.log(max(denom, 1e-12)))

        n_names = list(self.nests.keys())
        iv_arr = np.array([inclusive_vals[k] for k in n_names], dtype=np.float64)
        iv_max = float(np.max(iv_arr))
        iv_exp = np.exp(iv_arr - iv_max)
        nest_p = iv_exp / float(np.sum(iv_exp))

        probs: dict[str, float] = {}
        for nk, np_val in zip(n_names, nest_p):
            for act, cp in cond_probs[nk].items():
                probs[act] = float(np_val * cp)
        return probs

    def sample_action(
        self,
        utilities: dict[str, float],
        np_rng: np.random.Generator,
        temperature: float = 1.0,
    ) -> tuple[str, dict[str, float]]:
        """Sample one strategic action from the Nested-GEV distribution."""
        probs = self.choice_probabilities(utilities, temperature=temperature)
        actions = list(probs.keys())
        p_vec = np.array([probs[a] for a in actions], dtype=np.float64)
        p_vec = p_vec / float(np.sum(p_vec))
        idx = int(np_rng.choice(len(actions), p=p_vec))
        return actions[idx], probs


def adapt_agent_weights(
    weights: dict[str, float],
    feature_deltas: dict[str, float],
    reward: float,
    lr: float = 0.08,
) -> dict[str, float]:
    """Online contextual-bandit / multiplicative utility drift with soft bounds [0.10, 2.50]."""
    updated = dict(weights)
    for k, feat in feature_deltas.items():
        base = float(updated.get(k, 0.50))
        step = float(lr) * float(reward) * float(feat)
        updated[k] = round(max(0.10, min(2.50, base + step)), 4)
    return updated


def sample_frechet_black_swan(
    np_rng: np.random.Generator,
    xi: float = 0.36,
    threshold: float = 6.5,
) -> tuple[bool, float]:
    """Sample a Fréchet heavy-tail GEV draw (xi > 0) for rare absurdities, coincidences & miracles."""
    u = float(np.clip(np_rng.random(), 1e-9, 1.0 - 1e-9))
    val = ((-math.log(u)) ** (-abs(float(xi))) - 1.0) / max(abs(float(xi)), 1e-6)
    return val >= float(threshold), round(val, 3)

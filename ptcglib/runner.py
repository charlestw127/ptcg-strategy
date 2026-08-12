"""Shared agent runner used by both submissions.

Loads the deck, builds the (cached) deck profile, and routes each decision to the
policy and/or the search planner depending on the agent ``mode``. Every path is
guarded so the worst case is a legal fallback selection — never a crash.
"""

from __future__ import annotations

import os
import sys

from . import carddata as cd  # noqa: F401  (ensures engine tables build at import)
from .policy import DeckProfile, Policy, legal_fallback, legal_fallback_from_dict
from . import searchapi

try:
    from cg.api import SelectType, to_observation_class
    _ENGINE_OK = True
except Exception:  # pragma: no cover
    _ENGINE_OK = False


def load_deck(agent_dir=None) -> list:
    """Find and read deck.csv (local dev or unpacked on the Kaggle ladder)."""
    candidates = []
    if agent_dir:
        candidates.append(os.path.join(agent_dir, "deck.csv"))
    candidates += ["deck.csv", "/kaggle_simulations/agent/deck.csv"]
    candidates += [os.path.join(p, "deck.csv") for p in sys.path if p]
    for path in candidates:
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    deck = [int(x) for x in f.read().splitlines() if x.strip()]
                if len(deck) == 60:
                    return deck
        except Exception:
            continue
    raise FileNotFoundError("deck.csv (60 ids) not found next to main.py")


def make_agent(deck, mode="search"):
    """Return an ``agent(obs_dict) -> list[int]`` closure.

    mode="rules"  -> policy + lethal/best-attack search on attack decisions.
    mode="search" -> policy + per-call turn lookahead on every MAIN decision.
    """
    profile = DeckProfile(deck)

    def _is_main(select):
        try:
            return select.type == SelectType.MAIN
        except Exception:
            return False

    def agent(obs_dict: dict) -> list:
        # Deck-selection step.
        try:
            if isinstance(obs_dict, dict) and obs_dict.get("select") is None:
                return deck
        except Exception:
            pass
        if not _ENGINE_OK:
            return legal_fallback_from_dict(obs_dict if isinstance(obs_dict, dict) else {})
        try:
            obs = to_observation_class(obs_dict)
            if obs.select is None:
                return deck
            if obs.current is None:
                return legal_fallback(obs.select)

            # Search-assisted decisions on MAIN selections.
            if _is_main(obs.select):
                try:
                    if mode == "search":
                        picked = searchapi.plan_main_selection(obs, profile)
                        if picked is not None:
                            return picked
                    elif mode == "rules":
                        picked = searchapi.lethal_or_best_attack(obs, profile)
                        if picked is not None:
                            return picked
                except Exception:
                    pass  # fall through to the policy

            # Default: pure policy.
            try:
                return Policy(obs, profile).choose()
            except Exception:
                return legal_fallback(obs.select)
        except Exception:
            return legal_fallback_from_dict(obs_dict if isinstance(obs_dict, dict) else {})

    return agent

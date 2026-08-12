"""Pokémon TCG AI Battle Challenge — submission entry point.

One agent: the deck-agnostic scoring policy (ptcglib/policy.py) plus per-turn
forward search (ptcglib/searchapi.py) on the engine's search API — at every MAIN
decision it simulates the top candidate actions, greedily completes the turn for
each, and plays the line whose end-of-turn board evaluates best.

It pilots the deck in deck.csv next to this file — shipped as the Teal Mask
Ogerpon ex list (see decks/registry.py), built to attack the live ladder meta.

Every path is guarded: the worst case is always a legal fallback selection
(a crash = an illegal move = an instant loss).

Build the submission tarball with:  bash build_submission.sh
"""

import os
import sys

# IMPORTANT: Kaggle loads this file with exec() in a bare namespace where
# ``__file__`` is NOT defined, and it already appends the agent directory to
# sys.path for us. So we must guard any ``__file__`` use or the agent crashes at
# import (NameError) before ``agent`` is ever defined — an instant validation fail.
_here = None
try:
    _here = os.path.dirname(os.path.abspath(__file__))
    if _here not in sys.path:
        sys.path.insert(0, _here)
except NameError:
    pass  # on Kaggle: rely on the agent dir already being on sys.path

from ptcglib.runner import load_deck, make_agent  # noqa: E402

DECK = load_deck(_here)
agent = make_agent(DECK, mode="search")  # last callable in this module = the agent

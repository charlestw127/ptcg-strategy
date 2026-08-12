"""Local evaluation harness — measure which decks the agents pilot best.

Plays full games with the real engine (kaggle-environments "cabt") between
(deck, agent-mode) pairs and reports win rates. Used to answer "whatever the
agent pilots best": run a round-robin gauntlet of the candidate decks and rank
them, then compare the rules vs search agent on the winners.

Usage:
    python harness.py gauntlet --games 4            # rank decks (rules agent)
    python harness.py match lightning_box fighting_box --games 10
    python harness.py agents lightning_box --games 10   # rules vs search, one deck

Note: the engine's search API uses a process-global handle, so two *search*
agents must not share a game. The harness keeps at most one search side per game.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys
import warnings
from collections import defaultdict

warnings.filterwarnings("ignore")
os.environ.setdefault("PYTHONWARNINGS", "ignore")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging
logging.disable(logging.CRITICAL)

from kaggle_environments import make  # noqa: E402
from ptcglib.runner import make_agent  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DECK_DIR = os.path.join(HERE, "decks")


def load_deck(name) -> list:
    path = name if os.path.exists(name) else os.path.join(DECK_DIR, f"{name}.csv")
    if not os.path.exists(path) and os.path.exists(os.path.join(HERE, f"{name}.csv")):
        path = os.path.join(HERE, f"{name}.csv")
    return [int(x) for x in open(path, encoding="utf-8") if x.strip()]


def all_deck_names() -> list:
    names = [os.path.splitext(os.path.basename(p))[0]
             for p in sorted(glob.glob(os.path.join(DECK_DIR, "*.csv")))]
    return names


def play_game(deckA, modeA, deckB, modeB) -> int:
    """Return 0 if player A wins, 1 if player B wins, -1 on draw/unknown."""
    a = make_agent(deckA, mode=modeA)
    b = make_agent(deckB, mode=modeB)
    env = make("cabt", configuration={"decks": [deckA, deckB]})
    env.run([a, b])
    ra = env.state[0]["reward"]
    rb = env.state[1]["reward"]
    if ra is None or rb is None:
        return -1
    if ra > rb:
        return 0
    if rb > ra:
        return 1
    return -1


def match(nameA, nameB, modeA="rules", modeB="rules", games=10, quiet=False):
    """Play `games` games, alternating who goes first. Return (winsA, winsB, draws)."""
    dA, dB = load_deck(nameA), load_deck(nameB)
    wa = wb = dr = 0
    for g in range(games):
        if g % 2 == 0:
            r = play_game(dA, modeA, dB, modeB)
            res = "A" if r == 0 else "B" if r == 1 else "D"
        else:  # swap sides to cancel first-player advantage
            r = play_game(dB, modeB, dA, modeA)
            res = "B" if r == 0 else "A" if r == 1 else "D"
        if res == "A":
            wa += 1
        elif res == "B":
            wb += 1
        else:
            dr += 1
        if not quiet:
            print(f"  game {g+1}/{games}: {res}", flush=True)
    return wa, wb, dr


def gauntlet(mode="rules", games=4):
    names = all_deck_names()
    print(f"Decks: {names}\nAgent: {mode}, {games} games/matchup "
          f"(round-robin, sides alternated)\n")
    wins = defaultdict(int)
    played = defaultdict(int)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            wa, wb, dr = match(names[i], names[j], mode, mode, games, quiet=True)
            wins[names[i]] += wa
            wins[names[j]] += wb
            played[names[i]] += wa + wb + dr
            played[names[j]] += wa + wb + dr
            print(f"{names[i]:>14} {wa:2d} - {wb:<2d} {names[j]:<14} "
                  f"(draws {dr})", flush=True)
    print("\n=== Ranking (win rate across the field) ===")
    rows = []
    for n in names:
        wr = wins[n] / played[n] if played[n] else 0.0
        rows.append((wr, wins[n], played[n], n))
    for wr, w, p, n in sorted(rows, reverse=True):
        print(f"  {n:>14}  {wr*100:5.1f}%  ({w}/{p})")
    return rows


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gauntlet")
    g.add_argument("--mode", default="rules")
    g.add_argument("--games", type=int, default=4)
    m = sub.add_parser("match")
    m.add_argument("a"); m.add_argument("b")
    m.add_argument("--modeA", default="rules"); m.add_argument("--modeB", default="rules")
    m.add_argument("--games", type=int, default=10)
    ag = sub.add_parser("agents")
    ag.add_argument("deck")
    ag.add_argument("--games", type=int, default=10)
    args = ap.parse_args()

    if args.cmd == "gauntlet":
        gauntlet(args.mode, args.games)
    elif args.cmd == "match":
        wa, wb, dr = match(args.a, args.b, args.modeA, args.modeB, args.games)
        print(f"\n{args.a} ({args.modeA}) {wa} - {wb} {args.b} ({args.modeB})  draws {dr}")
    elif args.cmd == "agents":
        # rules-deck vs search-deck (same deck), search agent on one side only
        wa, wb, dr = match(args.deck, args.deck, "rules", "search", args.games)
        print(f"\n{args.deck}: rules {wa} - {wb} search  draws {dr}")


if __name__ == "__main__":
    main()

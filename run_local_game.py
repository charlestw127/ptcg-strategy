"""Play a full local game with the real engine and write result.html to watch.

    python run_local_game.py                       # rules vs search, ogerpon mirror
    python run_local_game.py rules search          # choose agent modes
    python run_local_game.py search rules ogerpon grimmsnarl

Args (all optional): modeA modeB [deckA] [deckB].
  modes: "rules" | "search"   decks: a name in decks/ (default: ogerpon)

A clean finish with rewards printed = the plumbing works. Requires:
    pip install kaggle-environments==1.30.1
and the engine cg/ importable next to this file.
"""
import os
import sys
import warnings
import logging

warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kaggle_environments import make  # noqa: E402
from ptcglib.runner import make_agent  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    for p in (os.path.join(HERE, "decks", f"{name}.csv"),
              os.path.join(HERE, f"{name}.csv"),
              os.path.join(HERE, "deck.csv")):
        if os.path.exists(p):
            return [int(x) for x in open(p, encoding="utf-8") if x.strip()]
    raise FileNotFoundError(name)


a = sys.argv
modeA = a[1] if len(a) > 1 else "rules"
modeB = a[2] if len(a) > 2 else "search"
deckA = load(a[3] if len(a) > 3 else "ogerpon")
deckB = load(a[4] if len(a) > 4 else (a[3] if len(a) > 3 else "ogerpon"))

env = make("cabt", configuration={"decks": [deckA, deckB]})
env.run([make_agent(deckA, mode=modeA), make_agent(deckB, mode=modeB)])

with open("result.html", "w", encoding="utf-8") as f:
    f.write(env.render(mode="html"))

print(f"Game finished: {modeA} vs {modeB}")
print("rewards:", env.state[0]["reward"], env.state[1]["reward"],
      "| open result.html to watch it.")

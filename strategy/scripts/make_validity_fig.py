"""figG_validity — does the local gauntlet predict real ladder strength?

Scatter of local round-robin winrate vs measured ladder archetype winrate for
the five decks whose archetypes appear in the live meta dataset.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt  # noqa: E402
from style import (SURFACE, INK, INK2, MUTED, GRID, BASE, BLUE, ORANGE, strip)  # noqa: E402

FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures")
os.makedirs(FIGS, exist_ok=True)

# measured 2026-08-10 (see analysis/evaluator_validity.md)
DATA = [
    # name,             local %, ladder %
    ("Mega Lopunny ex",     58.3, 64.2),
    ("Teal Mask Ogerpon ex", 75.0, 60.8),
    ("Dragapult ex",        25.0, 59.2),
    ("Mega Kangaskhan ex",  58.3, 50.9),
    ("Marnie's Grimmsnarl ex", 33.3, 48.8),
]
R, RHO = 0.34, 0.30

fig, ax = plt.subplots(figsize=(9.4, 5.4))
fig.subplots_adjust(left=0.10, right=0.97, top=0.76, bottom=0.13)

ax.plot([0, 100], [0, 100], color=BASE, lw=1, ls=(0, (3, 3)), zorder=1)
ax.text(88, 90, "perfect predictor", fontsize=8.4, color=MUTED, rotation=38,
        ha="center", va="bottom")

for name, lo, la in DATA:
    off = abs(lo - la)
    color = ORANGE if off > 20 else BLUE
    ax.scatter([lo], [la], s=90, color=color, zorder=4,
               edgecolor=SURFACE, linewidth=2)
    dx, ha = (2.6, "left") if lo < 60 else (-2.6, "right")
    ax.text(lo + dx, la, name, fontsize=9, color=INK2, va="center", ha=ha)
    if off > 20:  # draw the error to the diagonal
        ax.plot([lo, la], [la, la], color=ORANGE, lw=1.1, ls=(0, (2, 2)), zorder=2)

ax.set_xlim(0, 100)
ax.set_ylim(35, 75)
ax.set_xlabel("winrate in our local gauntlet (%)", fontsize=9.5)
ax.set_ylabel("measured ladder winrate (%)", fontsize=9.5)
ax.grid(color=GRID, lw=0.8, zorder=0)
strip(ax)
ax.text(3, 71, f"Pearson r = +{R:.2f}\nSpearman ρ = +{RHO:.2f}   (n = 5)",
        fontsize=10, color=INK, fontweight="bold", va="top")
ax.text(3, 63.5, "orange = the two evolution decks our\nsparring pilot cannot play properly",
        fontsize=8.6, color=ORANGE, va="top")

fig.suptitle("The evaluator-validity check: local results barely predict real ladder strength",
             fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
fig.text(0.02, 0.885, "Self-play evaluation rewards decks that beat a weak pilot, and punishes decks that need skill — "
         "so it cannot be trusted to rank decks.", fontsize=9, color=MUTED)
fig.savefig(os.path.join(FIGS, "figG_validity.png"), dpi=200)
print("wrote figG_validity.png")

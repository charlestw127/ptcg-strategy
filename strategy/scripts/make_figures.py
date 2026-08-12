"""Figures for the strategy writeup (v2: meta-agnostic robust optimization).

figA_pipeline    — the deck-construction model: pool -> roles -> template ->
                   seeds -> gauntlet -> maximin hill-climb -> ship
figB_convergence — objective over evaluations (reads ptcg/decks/opt_log.jsonl)
figC_spread      — per-theme winrate: seed decks vs the final deck
figD_engine      — the deck's turn loop (concept diagram)
figE_architecture— the play agent (policy + search + guard + fallback)
figF_consistency — repeated blocks + seat split (reads consistency_log.json)

Run:  python scripts/make_figures.py   (from the strategy/ repo root)
Figures that depend on logs are skipped silently until the logs exist.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt  # noqa: E402
from style import (SURFACE, INK, INK2, MUTED, GRID, BASE, BLUE, ORANGE, AQUA,
                   VIOLET, SEQ, strip, box, arr)  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(HERE, "..", "figures")
PTCG = r"c:\Users\Charles\Documents\Code\ptcg"
OPT_LOG = os.path.join(PTCG, "decks", "opt_log.jsonl")
CONS_LOG = os.path.join(PTCG, "decks", "consistency_log.json")
os.makedirs(FIGS, exist_ok=True)

THEMES = {"grimmsnarl": "evolution\nself-accel", "lopunny": "switch\naggro",
          "mega_kanga": "coin-flip\ntank", "hooh_fire": "fire\naggro",
          "dragapult": "spread /\nstarve", "typhlosion": "1-prize\nrace",
          "ogerpon": "energy\nscaling"}

LB, LO, LA, LV = "#e3eefb", "#fdeae2", "#e2f5ee", "#eceafa"


def figA_pipeline():
    fig, ax = plt.subplots(figsize=(10.8, 5.6))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.82, bottom=0.04)
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    box(ax, 0.2, 5.6, 2.9, 1.2, "CARD POOL (1,267 cards)\nengine tables + text parsers\n→ role classification", LB, BLUE, fs=8.8)
    box(ax, 3.6, 5.6, 3.4, 1.2, "TEMPLATE (the fixed thesis)\n~1/3 cycle Pokémon · ~2/3 items\nlow energy · colorless costs", LV, VIOLET, fs=8.8, weight="bold")
    box(ax, 7.5, 5.6, 3.1, 1.2, "SEED DECKS\n4 instantiations of the template\n(different attacker cores)", LB, BLUE, fs=8.8)

    box(ax, 0.2, 3.1, 4.6, 1.5,
        "7-THEME GAUNTLET\nevolution self-accel · switch aggro · coin-flip tank\nfire aggro · spread/starve · 1-prize race · energy-scaling\n(full games, real engine, seats alternated)",
        LO, ORANGE, fs=8.6, weight="bold")
    box(ax, 5.6, 3.1, 5.0, 1.5,
        "MAXIMIN OBJECTIVE\nscore = (worst matchup winrate, mean)\na deck with no bad matchup beats\na deck with a tall average",
        LA, AQUA, fs=8.8, weight="bold")

    box(ax, 2.6, 0.6, 5.6, 1.4,
        "HILL-CLIMB\nrole-preserving mutations: attacker swaps · item swaps ·\ncount shifts · ACE swap · energy↔draw — accept only on objective gain",
        LB, BLUE, fs=8.8)

    arr(ax, 3.1, 6.2, 3.6, 6.2)
    arr(ax, 7.0, 6.2, 7.5, 6.2)
    arr(ax, 8.9, 5.6, 3.6, 4.6, label="every candidate plays the full gauntlet")
    arr(ax, 4.8, 3.85, 5.6, 3.85)
    arr(ax, 7.2, 3.1, 6.6, 2.0)
    arr(ax, 4.4, 2.0, 2.5, 3.1, label="mutate & re-evaluate", dy=-0.5)
    ax.annotate("", xy=(10.5, 1.3), xytext=(8.2, 1.3),
                arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.3), zorder=2)
    ax.text(9.3, 1.5, "ship the survivor", fontsize=8.6, color=INK2, ha="center")

    fig.suptitle("Deck construction as robust search: the pool is the search space, the gauntlet is the loss function",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, "The template encodes the human prior (a self-cycling item engine); the optimizer decides every card choice inside it.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figA_pipeline.png"), dpi=200)
    plt.close(fig)


def figD_engine():
    fig, ax = plt.subplots(figsize=(10.4, 5.8))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.80, bottom=0.04)
    ax.set_xlim(0, 10.4)
    ax.set_ylim(0, 7.4)
    ax.axis("off")

    box(ax, 0.3, 5.6, 3.0, 1.3, "DRAW ABILITIES (free, every turn)\nRun Errand: draw 2\nRun Away Draw: draw 3, self-recycle", LB, BLUE, fs=8.6, weight="bold")
    box(ax, 3.9, 5.6, 3.0, 1.3, "ITEM TUTOR\nPatrat's Procurement:\nfetch the exact item needed", LB, BLUE, fs=8.6)
    box(ax, 7.5, 5.6, 2.7, 1.3, "ITEM SUITE (~2/3 of deck)\nsearch · energy-to-hand ·\nheal · gust · recovery", LO, ORANGE, fs=8.6)

    box(ax, 0.3, 3.2, 4.6, 1.3,
        "6 ENERGY, NEVER STRANDED\nEnergy Search/Retrieval put it in hand ·\nEnergy Switch / Powerglass move & re-attach it", LO, ORANGE, fs=8.6, weight="bold")
    box(ax, 5.6, 3.2, 4.5, 1.3,
        "COLORLESS ATTACKERS ONLY\nany energy powers any attacker —\nno dead draws, no color math", LA, AQUA, fs=8.6, weight="bold")

    box(ax, 2.7, 0.7, 5.2, 1.4,
        "ATTACK EVERY TURN\n300 HP Mega Kangaskhan 200+ · single-prize bodies for the trade ·\nBloodmoon Ursaluna: 240 for ONE energy when behind on prizes", LA, AQUA, fs=8.6, weight="bold")

    arr(ax, 1.8, 5.6, 2.2, 4.5)
    arr(ax, 5.4, 5.6, 4.4, 4.5, label="items reach the hand")
    arr(ax, 8.8, 5.6, 7.6, 4.5)
    arr(ax, 2.6, 3.2, 4.2, 2.1)
    arr(ax, 7.8, 3.2, 6.4, 2.1)
    arr(ax, 8.0, 1.4, 9.6, 1.4)
    ax.text(9.75, 1.4, "KO", fontsize=10, color=INK, ha="left", va="center", fontweight="bold")
    ax.annotate("draw abilities replace every card spent",
                xy=(1.2, 5.6), xytext=(0.4, 2.5), fontsize=8, color=MUTED,
                arrowprops=dict(arrowstyle="-|>", color=BASE, lw=1.1,
                                connectionstyle="arc3,rad=0.4"))

    fig.suptitle("The engine loop: a deck that refuels itself every single turn",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, "Roughly 1/3 Pokémon whose job is drawing and fetching, 2/3 items + a 6-energy base the engine keeps in the right place.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figD_engine.png"), dpi=200)
    plt.close(fig)


def figE_architecture():
    fig, ax = plt.subplots(figsize=(10.6, 6.4))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.84, bottom=0.03)
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 8.6)
    ax.axis("off")

    box(ax, 0.2, 7.1, 2.6, 1.1, "Engine observation\n(state + legal options)", "#f0efec", BASE)
    box(ax, 3.4, 7.1, 3.4, 1.1, "DeckProfile (static, once)\nattackers · evolution lines · ace ·\nenergy-scaling attackers", LB, BLUE, fs=8.6)
    box(ax, 7.6, 7.1, 2.8, 1.1, "Card-data layer\nscaling / snipe attack parser,\nweakness, roles from text", LB, BLUE, fs=8.6)

    box(ax, 0.2, 4.9, 3.6, 1.5,
        "SCORING POLICY (every decision)\nscores all legal options:\nattack · ability · evolve · attach ·\ntrainers · gust targets · discards",
        LB, BLUE, fs=8.8, weight="bold")
    box(ax, 4.9, 4.9, 5.5, 1.5,
        "FORWARD SEARCH (MAIN decisions)\nfor each top-K candidate: simulate via search_begin/step\n→ greedy-complete our turn → evaluate end-of-turn board\n(own deck reconstructed from the 60-card list − seen zones)",
        LO, ORANGE, fs=8.8, weight="bold")

    box(ax, 3.3, 2.7, 4.0, 1.2,
        "MARGIN GUARD\nsearch may override the policy pick\nonly on a clear evaluation gain",
        LA, AQUA, fs=8.8, weight="bold")

    box(ax, 3.6, 0.6, 3.4, 1.1, "LEGAL FALLBACK\nany failure → a legal selection\n(an illegal move = instant loss)", "#f0efec", BASE, fs=8.6)

    arr(ax, 1.5, 7.1, 1.7, 6.4)
    arr(ax, 5.1, 7.1, 5.0, 6.4)
    arr(ax, 9.0, 7.1, 7.6, 6.35)
    arr(ax, 2.0, 4.9, 4.4, 3.6, label="baseline pick")
    arr(ax, 7.6, 4.9, 6.3, 3.9, label="best simulated line")
    arr(ax, 4.6, 2.7, 4.6, 1.7, ls=(0, (3, 3)))
    ax.text(4.45, 2.2, "exception path", fontsize=8, color=MUTED, ha="right", va="center")
    ax.annotate("", xy=(10.3, 2.3), xytext=(7.3, 2.3),
                arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.3), zorder=2)
    ax.text(8.8, 2.5, "chosen selection → engine", fontsize=9, color=INK2,
            ha="center", va="bottom")

    fig.suptitle("The play agent: score everything, search the promising lines, never make an illegal move",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, "One deck-agnostic brain: the deck list + engine card data parameterize the policy — no hardcoded card IDs anywhere.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figE_architecture.png"), dpi=200)
    plt.close(fig)


def _load_evals():
    if not os.path.exists(OPT_LOG):
        return []
    return [json.loads(l) for l in open(OPT_LOG, encoding="utf-8") if l.strip()]


def figB_convergence():
    evals = [e for e in _load_evals() if e["games_per"] >= 4 and e["tag"] != "final"]
    if not evals:
        print("no evals yet; skipping figB")
        return
    xs = list(range(1, len(evals) + 1))
    mins = [e["min_wr"] * 100 for e in evals]
    means = [e["mean_wr"] * 100 for e in evals]
    inc, best = [], None
    for e in evals:
        key = (e["min_wr"], e["mean_wr"])
        if best is None or key > best:
            best = key
        inc.append(best[0] * 100)

    fig, ax = plt.subplots(figsize=(9.6, 4.8))
    fig.subplots_adjust(left=0.09, right=0.97, top=0.78, bottom=0.14)
    ax.scatter(xs, means, s=26, color=ORANGE, zorder=3, label="candidate mean")
    ax.scatter(xs, mins, s=26, color=BLUE, zorder=4, label="candidate worst matchup")
    ax.step(xs, inc, where="post", color=BLUE, lw=2.2, zorder=5,
            label="best worst-matchup so far")
    ax.axhline(50, color=BASE, lw=1, ls=(0, (3, 3)), zorder=1)
    ax.set_xlabel("candidate evaluation (4 seeds, then hill-climb mutations)", fontsize=9.5)
    ax.set_ylabel("winrate vs gauntlet (%)", fontsize=9.5)
    ax.set_ylim(0, 100)
    ax.set_xticks(xs)
    ax.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    strip(ax)
    ax.legend(frameon=False, fontsize=8.6, loc="upper left", labelcolor=INK2)

    fig.suptitle("What the optimizer saw: every candidate's gauntlet result, and the rising floor",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, "The objective is the BLUE floor (worst matchup), not the orange mean — robustness is the thing being maximized.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figB_convergence.png"), dpi=200)
    plt.close(fig)


def figC_spread():
    evals = _load_evals()
    seeds = [e for e in evals if e["tag"].startswith("seed:") and e["games_per"] >= 4]
    finals = [e for e in evals if e["tag"] == "final"]
    if not seeds:
        print("no seed evals; skipping figC")
        return
    show = finals[-1] if finals else max(
        (e for e in evals if e["games_per"] >= 4), key=lambda e: (e["min_wr"], e["mean_wr"]))
    order = list(THEMES)

    fig, ax = plt.subplots(figsize=(9.8, 4.9))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.78, bottom=0.17)
    for s in seeds:
        ys = [s["per_matchup"][o][0] / max(1, sum(s["per_matchup"][o][:2])) * 100
              for o in order]
        ax.plot(range(len(order)), ys, color=BASE, lw=1.1, alpha=0.9, zorder=2)
    ys = [show["per_matchup"][o][0] / max(1, sum(show["per_matchup"][o][:2])) * 100
          for o in order]
    ax.plot(range(len(order)), ys, color=BLUE, lw=2.6, zorder=4, marker="o",
            markersize=6, markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.axhline(50, color=BASE, lw=1, ls=(0, (3, 3)), zorder=1)
    ax.text(len(order) - 1.45, 52, "50%", fontsize=8, color=MUTED)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([THEMES[o] for o in order], fontsize=8.6, color=INK2)
    ax.set_ylim(0, 100)
    ax.set_ylabel("winrate (%)", fontsize=9.5)
    ax.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    strip(ax)
    ax.text(0.1, 92, "final deck (ship agent)", color=BLUE, fontsize=9.5, fontweight="bold")
    ax.text(0.1, 84, "seed decks (screening pilot)", color=MUTED, fontsize=9)

    fig.suptitle("Strength across matchups: the optimized deck vs its own starting points",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, f"Blue = shipped deck ({show['games_per']} games per matchup). Gray = the four seed instantiations before optimization.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figC_spread.png"), dpi=200)
    plt.close(fig)


def figF_consistency():
    if not os.path.exists(CONS_LOG):
        print("no consistency log; skipping figF")
        return
    data = json.load(open(CONS_LOG, encoding="utf-8"))
    recs = [r for r in data["records"] if r["win"] >= 0]
    order = list(THEMES)

    def wr(sel):
        sel = list(sel)
        return 100 * sum(r["win"] for r in sel) / max(1, len(sel))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.0, 4.7),
                                 gridspec_kw={"width_ratios": [2.4, 1]})
    fig.subplots_adjust(left=0.07, right=0.97, top=0.76, bottom=0.18, wspace=0.24)

    # left: per-matchup, block 0 vs block 1 (repeatability dumbbell)
    for i, o in enumerate(order):
        b0 = wr(r for r in recs if r["opp"] == o and r["block"] == 0)
        b1 = wr(r for r in recs if r["opp"] == o and r["block"] == 1)
        a1.plot([i, i], [b0, b1], color=GRID, lw=2.4, zorder=2)
        a1.scatter([i], [b0], s=44, color=BLUE, zorder=3,
                   edgecolor=SURFACE, linewidth=1.4)
        a1.scatter([i], [b1], s=44, color=SEQ[2], zorder=3,
                   edgecolor=SURFACE, linewidth=1.4)
    a1.axhline(50, color=BASE, lw=1, ls=(0, (3, 3)), zorder=1)
    a1.set_xticks(range(len(order)))
    a1.set_xticklabels([THEMES[o] for o in order], fontsize=8.4, color=INK2)
    a1.set_ylim(0, 100)
    a1.set_ylabel("winrate (%)", fontsize=9.5)
    a1.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    strip(a1)
    a1.set_title("Two independent runs of every matchup", fontsize=10, loc="left",
                 color=INK2, pad=8)
    a1.scatter([], [], s=44, color=BLUE, label="run A")
    a1.scatter([], [], s=44, color=SEQ[2], label="run B")
    a1.legend(frameon=False, fontsize=8.4, loc="lower right", labelcolor=INK2)

    # right: seat split
    s0 = wr(r for r in recs if r["seat"] == 0)
    s1 = wr(r for r in recs if r["seat"] == 1)
    a2.bar([0, 1], [s0, s1], width=0.56, color=[BLUE, SEQ[2]], zorder=3)
    for x, v in ((0, s0), (1, s1)):
        a2.text(x, v + 2, f"{v:.0f}%", ha="center", fontsize=10,
                color=INK2, fontweight="bold")
    a2.axhline(50, color=BASE, lw=1, ls=(0, (3, 3)), zorder=1)
    a2.set_xticks([0, 1])
    a2.set_xticklabels(["seat 0", "seat 1"], fontsize=9, color=INK2)
    a2.set_ylim(0, 100)
    a2.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    strip(a2)
    a2.set_title("Winrate by seat", fontsize=10, loc="left", color=INK2, pad=8)

    n = len(recs)
    fig.suptitle("Consistency: the result repeats across runs and does not depend on the initial seat",
                 fontsize=12.3, x=0.02, ha="left", color=INK, fontweight="bold")
    fig.text(0.02, 0.885, f"{n} recorded games (ship agent vs the 7-theme gauntlet), split into two independent blocks and by starting seat.",
             fontsize=9, color=MUTED)
    fig.savefig(os.path.join(FIGS, "figF_consistency.png"), dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    figA_pipeline()
    figD_engine()
    figE_architecture()
    figB_convergence()
    figC_spread()
    figF_consistency()
    print("wrote figures to", os.path.abspath(FIGS))

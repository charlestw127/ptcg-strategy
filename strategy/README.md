# strategy — PTCG AI Battle Challenge, Strategy Category submission (v2)

Research writeup, analysis, and media gallery for **The Errand Engine** — a
meta-agnostic deck found by machine search over the card pool, submitted to
the [Strategy Category](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle-challenge-strategy)
(Kaggle Writeup + media gallery; judged on model approach, deck concept, and
report quality).

**The one-line thesis:** stop optimizing the mean against a guessed field;
optimize the floor against a diverse one. The deck-construction search
(template → 7-theme gauntlet → maximin hill-climb) lives in
`../ptcg/decks/optimize.py`; the shipped deck holds a positive record against
all seven strategy themes (worst 56%, mean 70%), repeats across independent
evaluation blocks (69.6% / 69.6%), and shows no seat dependence (68% / 71%).

## Contents

```
writeup/writeup.md        THE submission text
figures/                  media gallery (PNG, 200 dpi)
  figA_pipeline.png         the deck-construction search
  figB_convergence.png      optimizer log: the rising worst-case floor
  figC_spread.png           per-theme winrate, seeds vs shipped deck
  figD_engine.png           the Errand Engine turn loop
  figE_architecture.png     the play agent
  figF_consistency.png      independent blocks + seat split
analysis/
  model_approach.md         both searches, in depth; why not RL
  deck_construction.md      every slot's job; what the optimizer rejected
  evaluation.md             protocol, results, consistency, limitations
data/                     meta dataset snapshot (context for the v1 lesson)
scripts/
  style.py                  shared chart palette/helpers
  make_figures.py           regenerates every figure from the logs
  make_page.py              assembles the artifact page (figures inlined)
```

The agent, deck registry, optimizer, and verified `submission.tar.gz` live in
the sibling `ptcg/` repo. Primary logs: `ptcg/decks/opt_log.jsonl` (every
candidate evaluation) and `ptcg/decks/consistency_log.json` (112 per-game
records).

## Reproduce

```bash
# figures
python scripts/make_figures.py
# the whole deck search (from ../ptcg):
python -m decks.optimize screen --games 4
python -m decks.optimize refine --games 4 --steps 14
python -m decks.optimize final  --games 8 --blocks 2
```

# Pokémon TCG AI Battle Challenge — The Errand Engine

One agent for the [Pokémon TCG AI Battle Challenge](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle):
a deck-agnostic policy + per-turn forward search, piloting **The Errand
Engine** — a meta-agnostic, self-cycling item deck found by machine search
(`decks/optimize.py`) rather than by meta-chasing.

## The deck (and how it was found)

Template (fixed by design): ~1/3 Pokémon that cycle and fetch, ~2/3 items, a
low energy count, colorless-only attack costs. The optimizer instantiated the
template from the full card pool, evaluated candidates with complete games
against a **7-theme gauntlet** (every deck in `decks/registry.py`), and
hill-climbed a **maximin objective** — maximize the WORST matchup winrate.

The survivor: 4× Mega Kangaskhan ex (Run Errand: draw 2/turn; 200+ for any
three energy), the self-recycling Dunsparce→Dudunsparce draw line, 4× Patrat
(Procurement: fetch any Item), 2× Bloodmoon Ursaluna ex (240 damage at a cost
that shrinks as the opponent takes prizes — stronger when behind), single-prize
Hop's Snorlax for the trade, a 27-item toolbox, 5 supporters, 6 energy.

Final evidence (ship agent, 112 games, 2 independent blocks, seats
alternated): **positive vs all 7 themes — min 56%, mean 70%**; block A 69.6%
= block B 69.6%; seat split 68%/71%.

Full lists + the gauntlet: [decks/registry.py](decks/registry.py); the
optimizer and its logs: [decks/optimize.py](decks/optimize.py),
`decks/opt_log.jsonl`, `decks/consistency_log.json`.

## The agent

`main.py` (repo root) = the submission: policy + full search
(`ptcglib/runner.py` `mode="search"`). At every MAIN decision it simulates the
top candidate actions via the engine's `search_begin`/`search_step` API, greedily
completes the turn for each, and plays the line whose end-of-turn board
evaluates best — with the policy's own pick as the baseline that search must
beat by a margin. Every path falls back to a legal selection; it never crashes.

Policy features that carry this deck (all deck-agnostic, in `ptcglib/`):

- **Scaling-attack parser** (`carddata.scaling_damage_info`): reads
  "N \[more\] damage for each X" off the live board (energy on both actives,
  bench counts, hand counts...), then applies weakness — so Myriad Leaf Shower
  is valued at its real number and lethal is detected.
- **Energy-scaling awareness**: attackers whose damage grows with attached
  energy keep getting fed past their printed cost (tapered, no cliff), in the
  policy, the attach scoring, and the search evaluation.
- **Fuel protection**: for hand-attach decks, discards/putbacks/deck-searches
  protect one energy per Teal Dance body per turn.
- **Gust logic**: Boss's Orders is only played when the dragged-up target is a
  KO or energy-loaded; the target choice prefers KO-able / loaded bodies.
- **Own-deck-aware search**: rollouts predict our hidden zones from the actual
  60-card list minus visible cards, so simulated searches find real targets.

## Run it locally

```bash
pip install kaggle-environments==1.30.1     # match the ladder version
python run_local_game.py                    # rules vs search, ogerpon mirror
python harness.py match ogerpon grimmsnarl --modeA search --games 12
python harness.py gauntlet --games 6        # round-robin all decks in decks/
```

Local results (search agent vs rules-agent sparring decks, 12–16 games each,
sides alternated): **11–1 vs grimmsnarl**, **9–3 vs lopunny**, **9–3 vs
mega_kanga** — and against three purpose-built anti-Ogerpon counter decks:
**12–0 vs hooh_fire** (weakness ×2 hard-counter), **8–4 vs dragapult**,
**11–5 vs typhlosion** (single-prize OHKO racer). See decks/README.md.

## Build + verify + submit

```bash
bash build_submission.sh                    # -> submission.tar.gz (ogerpon)
python verify_submission.py submission.tar.gz
# expect: LOAD_OK ... DECK_OK ... GAME: statuses=(DONE,DONE) ... RESULT: PASS
kaggle competitions submit pokemon-tcg-ai-battle -f submission.tar.gz -m "Ogerpon search agent"
```

`verify_submission.py` reproduces Kaggle's loader exactly (exec without
`__file__`, bare namespace, last callable, isolated subprocess) — run it before
every submit.

## Layout

```
main.py                 THE submission entry point (search agent); loads deck.csv
deck.csv                the ogerpon deck (copy of decks/ogerpon.csv)
ptcglib/
  carddata.py           engine card/attack tables + scaling-attack parser
  policy.py             DeckProfile + generalized scoring policy
  searchapi.py          search-API planner (lethal check, turn lookahead, eval)
  runner.py             agent factory (mode="rules"|"search")
decks/registry.py       ogerpon + meta sparring decks (validator + CSV writer)
harness.py              local round-robin evaluator (win rates)
run_local_game.py       play a game, write result.html
build_submission.sh     package into submission.tar.gz
verify_submission.py    verify the tarball the way Kaggle loads it
cg/                     the engine (bundled into the submission)
```

## Tuning ideas

- Re-pull the live meta dataset; if the field shifts away from Grimmsnarl,
  rebuild the deck around the new weakness (`decks/registry.py`).
- Tune the `margin` in `searchapi.plan_main_selection` and `evaluate()` weights.
- The real ladder is the only reliable judge — change one thing at a time.

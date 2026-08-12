# Model approach — two searches, one above the game and one inside it

The entry's "model" is two coupled systems: an **offline deck-construction
search** (the innovation) and an **online play agent** (the executor). Both are
deliberately transparent: every decision either system makes is attributable
to a rule or an objective, which is what lets failures be diagnosed and fixed.

## 1. The deck-construction search (`ptcg/decks/optimize.py`)

**Search space.** The engine's own card tables (`all_card_data()`, 1,267
cards) are classified into roles by text parsers — attackers with live-board
damage semantics (scaling and fixed-snipe attacks parsed from text), draw
abilities, item tutors, energy movers, search/heal/gust/disruption trainers,
turn-ending trainers. The classification re-derives from the engine at import
time; a new expansion changes the roles without a code change.

**The template.** The human contribution is a single structural thesis, fixed
before the search: about one-third Pokémon whose jobs are drawing and
fetching, two-thirds trainers, an energy count of 5–8, and colorless-only
attack costs. The optimizer cannot leave the template — it can only find the
best deck *inside* it. This is a feature, not a limitation: it makes the
design claim falsifiable (the template either survives the gauntlet or it
does not) and it keeps the search space small enough that every candidate can
be evaluated with full games instead of proxies.

**Evaluation = full games, never heuristics.** Each candidate plays complete
games (real engine, the ladder's own `kaggle-environments` build, seats
alternated) against a seven-theme gauntlet. There is no learned value
function and no hand-tuned deck score to game; the only signal is winning.

**The maximin objective.** Candidates score `(worst matchup winrate, mean)`,
compared lexicographically. This is the formalization of "meta-agnostic":
the optimizer is paid to raise the floor, never to sharpen a spike. The
objective was chosen after our counter-meta predecessor demonstrated the
failure mode of mean-maximization against a guessed field (§ evaluation.md).

**The search procedure.**
1. *Screen*: four seed instantiations of the template — different attacker
   cores (Kangaskhan errand, Blissey toolbox, single-prize wall, Zangoose
   cycle) — each play the full gauntlet. Three cores were rejected on
   evidence; the Kangaskhan core survived (worst 25%, mean 54% under the
   fast screening pilot).
2. *Hill-climb*: role-preserving mutations — attacker substitution, item
   swaps within role, count shifts, ACE SPEC swaps, energy↔draw trades —
   accepted only on objective gain. The accepted mutation of the run
   replaced a generic Pokémon-search item with Roto-Stick (dig 4 for
   supporters), doubling the worst-matchup winrate: in a 5-supporter deck,
   *finding the gust supporter is the bottleneck*, and the optimizer found
   that out by playing games, not by theory.
3. *Final*: the survivor is re-evaluated under the ship agent with per-game
   logging (blocks, seats) — the consistency evidence.

Every candidate evaluation is appended to `opt_log.jsonl`; the convergence
figure is a plot of the log, not a reconstruction.

## 2. The play agent (`ptcg/ptcglib/`)

A deck-agnostic scoring policy wrapped in forward search — identical
architecture for every deck it pilots, parameterized only by the deck list
and card data:

- **Scoring policy** (every decision): all legal options scored — attacks by
  live-board damage with prize-weighted KO bonuses; draw/accel abilities
  first-classed; gust held until a dragged-up target pays; fuel-protecting
  discard logic; turn-ending trainers played strictly last.
- **Forward search** (main decisions): top-K candidate actions simulated via
  the engine's `search_begin`/`search_step`; greedy turn completion; board
  evaluation; the policy's own pick as a margin-guarded baseline. Hidden-zone
  prediction reconstructs our real remaining deck (60-list minus seen zones),
  so simulated searches find real cards.
- **Legal fallback** under everything: an illegal move is an instant loss,
  and the floor is what long ladder runs sample.

Search beats the bare policy 6–2 in controlled same-deck tests; decisions
average ~15 ms — far inside ladder time limits.

## 3. Why not reinforcement learning?

Three reasons, in order. *Distribution shift*: opponents rotate and the
engine appends new cards mid-competition; a policy trained against today's
field inherits exactly the over-fitting our objective exists to avoid.
*Attributability*: every loss under a transparent policy indicts a specific
rule, which we then fix — ten policy rules in this codebase came from an
adversarial review that tried to force misplays. *Data cost*: the
deck-construction layer needs thousands of full games to evaluate candidates;
spending the compute there, where the objective is robustness, bought more
measured winrate than any end-to-end training run of comparable budget could
demonstrate against a moving field.

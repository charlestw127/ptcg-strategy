# Measuring the Measuring Stick: What Two Failed Ladder Submissions Taught Us About Evaluating Deck Search

*Kaggle Writeup — PTCG AI Battle Challenge, Strategy Category.
Media gallery: Figures A–G (attached).*

## Summary

We built a system that searches the card pool for decks: a fixed engine
template, a seven-theme gauntlet as the loss function, and a maximin objective
that rewards raising the *worst* matchup. It worked exactly as designed — and
the deck it produced rated **218** on the live ladder. This writeup reports
that honestly, diagnoses it to two specific causes, and then does the thing we
should have done first: **measures whether our evaluator predicts real ladder
strength at all.** It does not (Pearson r = +0.34, n = 5). That single
measurement reorganized the whole approach, from "optimize winrate against our
own bot" to "enforce structural invariants that hold regardless of opponent,
and defer to real-agent data where it exists."

The deliverable is therefore not a magic decklist. It is a **method with a
calibrated confidence interval on its own outputs** — which we argue is the
more useful artifact for anyone building agents in this environment.

## 1. The system (Figure A)

The engine's card tables (1,267 cards) are classified into roles by text
parsers — attackers with live-board damage semantics, draw abilities, item
tutors, energy movers, gust/search/heal trainers. A **template** fixes the
design thesis (a self-cycling item engine: ~1/3 Pokémon that draw and fetch,
~2/3 trainers, low energy, colorless attack costs so any energy powers any
attacker). Seed instantiations are screened against a **seven-theme gauntlet**
— evolution self-acceleration, switch aggro, coin-flip tanking, fire aggro,
bench spread, a single-prize race, energy-stack scaling — and the survivor
enters a hill-climb of role-preserving mutations under a **maximin objective**
(worst matchup first, mean as tiebreak; Figure B).

The play agent (Figure E) is deck-agnostic: a scoring policy over every legal
option, wrapped in forward search through the engine's own simulator with a
margin-guarded baseline and a legal fallback under everything. Decisions
average 5 ms (p99 28 ms) — measured, because "timeouts" was the first
hypothesis we had to rule out when the ladder result came back.

## 2. Failure 1 — counter-meta (rating ≈ 500)

The first deck targeted the metagame: 63.8% of ladder games were one
Grass-weak archetype, so we built its counter and measured 11–1 against our
reconstruction of it. On the ladder it underperformed. The deck was a bet on
an *observed distribution*, and distributions shift; worse, our
"reconstruction" of the field was itself built from aggregate statistics, so
the benchmark inherited the guess. **Lesson: optimize the floor, not the mean
against a guessed field.** That produced the maximin objective above.

## 3. Failure 2 — the optimizer's own deck (rating 218)

The maximin search produced a Mega Kangaskhan item-cycle deck: positive
against all seven themes, worst matchup 56%, identical winrate across
independent evaluation blocks (69.6% / 69.6%), no seat dependence. It rated
**218 of 6,720 players**. Two causes, both measurable after the fact:

**(a) Prize economy.** Mega Kangaskhan ex surrenders **three prizes** per
knockout, and its draw ability only works from the Active Spot — so the
engine had to stand in the attack zone every turn. **Two knockouts ended the
game**, where every meta deck needs three or more.

**(b) Speed.** With six energy and one manual attachment per turn, a
three-energy attacker takes three turns to arm, and a knockout resets that
clock to zero. The decks that actually win on this ladder either attack for
one energy or accelerate — ours did neither.

Neither flaw is exotic. The question worth answering is why an evaluation
system built specifically to find robustness problems did not find these.

## 4. The diagnosis that mattered: the evaluator is invalid (Figure G)

Five of our decks reproduce archetypes with published ladder winrates measured
over thousands of games by **real agents**. We correlated our local results
against that ground truth:

| Deck | Local gauntlet | Real ladder |
|---|---|---|
| Mega Lopunny ex | 58.3% | 64.2% |
| Teal Mask Ogerpon ex | 75.0% | 60.8% |
| **Dragapult ex** | **25.0%** | **59.2%** |
| Mega Kangaskhan ex | 58.3% | 50.9% |
| **Marnie's Grimmsnarl ex** | **33.3%** | **48.8%** |

**Pearson r = +0.34, Spearman ρ = +0.30.** With n = 5 that is
indistinguishable from no relationship — and the errors are not random. The
two worst misses are the two *evolution* decks, which our sparring pilot
cannot play well. Self-play evaluation systematically **underrates decks that
reward skill and overrates decks that merely beat a weak pilot**.

That is precisely the deck the optimizer chose. The search did not
malfunction; it maximized a quantity ("beats our own bot") that we had assumed
was a proxy for the quantity we wanted ("beats real agents"). The assumption
was never tested until it had cost two submissions.

## 5. What we changed

**Structural constraints replace measured preferences.** Properties that hold
regardless of how the opponent plays are now hard gates in the optimizer,
because they do not depend on the evaluator being valid:

- `kos_to_lose() >= 3` — the worst-case number of knockouts that ends the
  game. This check *rejects the deck we shipped*, which is how we validated it.
- Attack costs concentrated at one to two energy, matching the tempo of decks
  that win on the real ladder.
- No attack that knocks out our own bench. This surfaced a genuine policy bug:
  the agent had no model of self-inflicted damage, so Earthquake ("30 damage
  to each of your Benched Pokémon") was scored on its output alone. It now
  prices self-damage at the prizes it would concede.

**Real-agent data outranks simulation.** Where the meta dataset and our
gauntlet disagree, the dataset wins — it is the only measurement in this
project taken against genuine opponents.

**The shipped deck follows from that rule, not from preference.** We reverted
to the Teal Mask Ogerpon ex build: the archetype our agent pilots best of
anything measured (75%, highest in the round-robin), a 60.8% real-agent ladder
winrate, structurally sound under the constraints above (all Basic, two energy
per turn of self-acceleration, three knockouts to lose), and empirically our
best ladder result to date.

## 6. Why this is the more useful result

Every entry in this competition faces the same hidden problem: **you cannot
evaluate an agent against the ladder without spending ladder submissions on
it.** Everyone therefore builds a proxy — self-play, a fixed gauntlet, a
scripted opponent — and the proxy's validity is almost never measured. Ours
was not, for two submissions.

The general lessons, stated so they transfer:

1. **Measure your evaluator before you trust its rankings.** One afternoon of
   correlation against real data would have saved both submissions.
2. **A self-play gauntlet is biased toward decks that punish your own bot's
   weaknesses** — the strategies most likely to look strong locally are the
   ones exploiting your pilot, and they fail against opponents that do not
   share those weaknesses.
3. **Prefer invariants to point estimates.** Structural properties (prize
   economy, setup speed, self-damage) hold under any opponent model;
   winrate differences of 5–15 points against a weak pilot do not.
4. **Report the failures.** A method whose confidence is calibrated by its own
   errors is worth more than one that reports only its best benchmark.

---

*Figures: (A) the deck-construction search; (B) optimizer convergence;
(C) per-theme strength; (D) the engine loop of the searched deck; (E) the play
agent; (F) consistency across blocks and seats; (G) the evaluator-validity
check.*

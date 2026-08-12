# Failure analysis: two ladder submissions, two different lessons

This project shipped two decks to the live ladder before the current one.
Both benchmarked well locally and both underperformed. The diagnoses are
different, and the second one changed the optimizer itself.

## Submission 1 — counter-meta Ogerpon: rating ≈ 500

**Design.** The live meta snapshot showed Marnie's Grimmsnarl ex in 63.8% of
ladder games and Grass-weak. We built a Teal Mask Ogerpon ex deck to punish
exactly that, and measured 11–1 against our reconstruction of it.

**What went wrong.** The deck was a bet on an observed field distribution.
Ladder fields shift, our reconstruction of the field was built from aggregate
statistics rather than real opponents, and a deck tuned to one matchup carries
its edge nowhere else.

**Lesson taken.** Stop optimizing the mean against a guessed field; optimize
the floor against a diverse one. This produced the maximin objective and the
seven-theme gauntlet.

## Submission 2 — the Kangaskhan cycle deck: rating 218 (rank ~6600/6720)

This one is more interesting, because the *method* was sound and the method
still shipped a bad deck.

**Symptom.** 218 is below random-play territory, so the first hypotheses were
technical. Both were ruled out with measurement:

| Hypothesis | Test | Result |
|---|---|---|
| Per-decision timeouts | latency profile over 710 real decisions | mean 5 ms, p99 28 ms, max 112 ms — not close to any limit |
| Agent crashing / illegal moves | submission verified against a faithful reproduction of the loader; agent vs random-legal opponent | loads clean, 6/8 vs random |

**Actual cause — prize economy.** The deck's engine was 4× Mega Kangaskhan ex.
A Mega ex gives up **three prizes** when knocked out, and *Run Errand only
works from the Active Spot*, so the deck's draw engine had to sit in the
attack zone every turn. Two knockouts on it end the game.

| Deck | 3-prize | 2-prize | 1-prize | KOs the opponent needs |
|---|---|---|---|---|
| **Shipped v2 (Kangaskhan cycle)** | **4** | 2 | 14 | **2** |
| Teal Mask Ogerpon (v1) | 0 | 4 | 6 | 3 |
| Marnie's Grimmsnarl | 0 | 4 | 12 | 3 |
| Ethan's Typhlosion | 0 | 3 | 12 | 3 |
| Dragapult ex | 0 | 4 | 8 | 3 |

**Why the optimizer missed it.** The gauntlet's opposing decks are piloted by
our own policy, and that policy does not hunt high-prize bodies — it attacks
what is in front of it. A flaw that only a prize-aware opponent punishes is
invisible to an evaluation whose opponents are not prize-aware. The
optimization was correct; the *simulator's opponent model* was the blind spot.

**Fixes applied.**

1. **A hard constraint, not a preference.** `optimize.kos_to_lose()` computes
   the worst-case number of knockouts that ends the game, and `template_ok()`
   now rejects any deck below four. The shipped v2 deck fails this check —
   the guard is validated by the fact that it would have blocked it.
2. **New seeds are prize-disciplined.** Three of the four current seed cores
   require six knockouts (every body is single-prize).
3. **A real policy bug found on the way.** The scoring policy had no model of
   self-inflicted damage: attacks like Earthquake ("also does 30 damage to
   each of your Benched Pokémon") and Dynamic Press ("80 damage to itself")
   were scored on their damage output alone. `carddata.self_damage()` now
   parses both forms and the policy prices them — chip damage as a mild
   penalty, a self-knockout at the prizes it hands the opponent.

**Lesson taken.** An objective can only see what its evaluator can punish.
Robustness constraints that no opponent in the gauntlet enforces must be
encoded structurally, as constraints on the deck, rather than left to be
discovered by play.

## What this says about the method

The pipeline's value is that both failures were *diagnosable in hours and
fixable as data*: the first became a new objective, the second became a
constraint plus a parser. Neither required rewriting the agent. The standing
risk that remains — stated plainly — is that a self-play gauntlet can only
punish the mistakes its own pilot knows how to punish, which is why the
structural guards exist alongside the measured winrates.

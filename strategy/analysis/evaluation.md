# Evaluation protocol — designed against self-deception

## Why the protocol looks like this

Our first entry taught the lesson the hard way. A counter-meta deck (Teal
Mask Ogerpon ex targeting the 64%-usage Grimmsnarl archetype) benchmarked
11–1 against our reconstruction of the ladder field — and underperformed on
the real ladder over an 18-hour run. The benchmark wasn't wrong; the *field
model* was. Any evaluation that scores a deck against a guessed opponent
distribution inherits the guess.

The v2 protocol removes the guess: the deck must beat **strategy shapes**,
not a predicted field. If it holds a positive record against every shape,
its ladder performance no longer depends on which shape the ladder happens
to be.

## The seven-theme gauntlet

| Deck | Theme it embodies |
|---|---|
| Marnie's Grimmsnarl ex | evolution + self-acceleration engine |
| Mega Lopunny ex | switch-aggro (re-armed hit-and-run) |
| Mega Kangaskhan ex | coin-flip tank / item cycle |
| Ethan's Ho-Oh ex | fire aggro with ability acceleration |
| Dragapult ex | bench spread + deliberate energy starvation |
| Ethan's Typhlosion | single-prize OHKO prize race |
| Teal Mask Ogerpon ex | energy-stack scaling (our own v1 deck) |

Provenance matters: three of the seven (Ho-Oh, Dragapult, Typhlosion) were
built by adversarial deck-builder agents whose explicit brief was to beat our
previous deck, and one (Ogerpon) *is* our previous deck. The gauntlet is
deliberately hostile — it contains the best counter-shapes we know how to
construct, not a convenience sample.

## Results (ship agent: policy + forward search)

112 recorded games — 2 independent blocks × 8 games × 7 matchups, seats
strictly alternated, real engine:

| Matchup | Record | Winrate |
|---|---|---|
| Mega Lopunny ex | 14–2 | 88% |
| Ethan's Ho-Oh ex | 12–4 | 75% |
| Dragapult ex | 12–4 | 75% |
| Marnie's Grimmsnarl ex | 11–5 | 69% |
| Teal Mask Ogerpon ex | 11–5 | 69% |
| Mega Kangaskhan ex | 9–7 | 56% |
| Ethan's Typhlosion | 9–7 | 56% |
| **Overall** | **78–34** | **69.6% · worst 56% · mean 70%** |

## Consistency evidence

- **Repeatability:** block A 39/56 (69.6%), block B 39/56 (69.6%) —
  identical overall results in two independent runs; per-matchup block pairs
  agree within the sampling error of 8-game halves.
- **Seat independence:** seat 0 → 67.9%, seat 1 → 71.4% (n = 56 each). The
  3.5-point gap is well inside binomial noise; the deck does not depend on
  moving first.
- **Spread compression:** best matchup 88%, worst 56% — a 32-point spread.
  The v1 counter-meta deck's tested spread ran 92% down to 56–67% against a
  *friendlier* set (and collapsed against the real field); the maximin
  objective bought a higher floor at the cost of the flashy ceiling, which
  is precisely the trade the rubric's robustness criteria describe.

## Limitations, stated plainly

1. **Pilot bias.** Gauntlet decks are piloted by our own policy (rules
   configuration). The protocol measures deck robustness under a fixed
   competent pilot, not against the ladder's population of unknown agents.
2. **Sample sizes.** 16 games per matchup bounds per-matchup winrates to
   ±~12pp at 95% confidence; the aggregate (112 games) is the reliable
   number.
3. **Screening noise.** The hill-climb's 4-game evaluations are noisy;
   the lexicographic maximin acceptance is deliberately conservative
   (few accepts) to avoid chasing noise. The final deck was re-validated
   at 16 games/matchup under the ship agent before shipping.
4. **The gauntlet is finite.** Seven themes cover the strategy shapes we
   could construct or observe; a genuinely novel shape is out of
   distribution. The mitigation is the pipeline itself: a new threat becomes
   a new gauntlet member, and the optimizer re-runs unattended.

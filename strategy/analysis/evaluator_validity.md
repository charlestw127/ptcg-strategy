# Is the evaluator valid? Measuring our own measuring stick

Two submissions failed on the live ladder despite strong local results. Before
building a third deck, we tested the instrument itself.

## The experiment

Five of our decks reproduce archetypes that appear in the live meta dataset,
which reports each archetype's winrate over thousands of games played by
**real ladder agents**. That gives a ground truth to correlate against. We ran
a round-robin among those five decks under a fixed pilot (6 games per pairing,
seats alternated) and compared each deck's local winrate to its measured
ladder winrate.

| Deck | Local gauntlet | Real ladder |
|---|---|---|
| Mega Lopunny ex | 58.3% | 64.2% |
| Teal Mask Ogerpon ex | 75.0% | 60.8% |
| **Dragapult ex** | **25.0%** | **59.2%** |
| Mega Kangaskhan ex | 58.3% | 50.9% |
| **Marnie's Grimmsnarl ex** | **33.3%** | **48.8%** |

**Pearson r = +0.34, Spearman ρ = +0.30 (n = 5).** With five points this is
statistically indistinguishable from no relationship.

## The mechanism

The two largest errors are the two evolution decks — Dragapult (spread damage
through a Stage 2 line) and Grimmsnarl (evolution self-acceleration). Our
sparring pilot plays neither well: it does not sequence Rare Candy lines
optimally, and it does not exploit spread damage. Decks that reward skill are
therefore *underrated* locally, while decks that simply beat an unskilled
opponent are *overrated*.

That is a systematic bias, not noise, and it points in the worst possible
direction for deck search:

> **A self-play gauntlet measures "how well does this deck beat our own bot",
> which is not the quantity we are optimizing.** The optimizer faithfully
> maximized the wrong objective — it selected the deck that best exploited a
> weak pilot, and that deck (Mega Kangaskhan cycle) rated 218 on the ladder.

## Consequences for the method

1. **Fine-grained deck ranking by local winrate is not supported by the
   evidence.** The maximin search remains a sound *procedure*, but its loss
   function needs a valid evaluator, and ours is not one at the resolution we
   were using it (differences of 5–15 percentage points are meaningless).
2. **Structural constraints are more trustworthy than measured winrates.**
   Properties like "the opponent needs at least three knockouts", "the primary
   attacker costs one or two energy", and "no attack knocks out our own
   bench" hold regardless of how the opponent plays. These are now hard
   constraints in the optimizer rather than things we hoped the gauntlet would
   discover.
3. **Real-agent data outranks simulation.** The meta dataset's archetype
   winrates are the only measurements in this project taken against genuine
   opponents. Where they conflict with local results, they win.

## What we shipped, and why

Given the above, the ladder submission reverted to the Teal Mask Ogerpon ex
build. The justification is evidence, not preference:

- it is the archetype our agent pilots best of anything we have measured
  (75% local, the highest in the round-robin);
- its archetype has a **60.8% real-agent ladder winrate**, third-highest in
  the dataset;
- it is structurally sound by the constraints above — all Basic Pokémon (no
  setup variance), self-accelerating (two energy per turn), and the opponent
  needs three knockouts;
- and empirically it is our best ladder result to date (≈500) versus the
  invented deck's 218.

The honest framing: we do not have an evaluator that can tell us whether a
*novel* deck will succeed on the ladder. We do have one that can tell us
whether a deck is structurally unsound, and we have real data about which
archetypes succeed. The submission uses both, and the writeup reports the
limitation rather than hiding it behind local winrates.

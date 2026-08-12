# Decks

60-card decks grounded in the engine's card pool (`all_card_data()`).
Definitions live in [registry.py](registry.py) as `(card_id, count)` rows;
`python -m decks.registry` validates every deck (60 cards, ≤4 copies **by
name**, ≤1 ACE SPEC, ≥1 Basic) and writes the `.csv` the engine consumes.

## The ship deck: `ogerpon` — Teal Mask Ogerpon ex

Built from the live ladder meta (2026-07-31): **Marnie's Grimmsnarl ex is ~64%
of the field and Grass-weak**, so the deck maximizes one thing — putting a
Grass attacker with self-acceleration into the Active Spot every game.

- **4× Teal Mask Ogerpon ex** (Basic 210 HP, Tera): **Teal Dance** — every copy,
  every turn: attach a Basic {G} from hand to itself *and draw a card*. The
  ability is the deck's draw engine, its acceleration, and its damage all at
  once, and a heuristic bot uses it perfectly. **Myriad Leaf Shower**
  (30 + 30 × every energy on both actives) one-shots a loaded Grimmsnarl
  through weakness — the opponent's Punk Up energy *adds to our damage*.
- **4× baby Teal Mask Ogerpon** (3× DRI print: Grass Kagura turn-1 acceleration,
  Ogre's Hammer 120; 1× TWM print: Ogre Comeback scales with their bench).
  Single-prize bodies that share the ex's energy.
- **2× Tapu Bulu**: single-prize Wood Hammer 220 — the answer to 300+ HP Megas
  (Kangaskhan, Lopunny) that Myriad can't cleanly one-shot; the prize trade
  (they give 3, we give 1) wins those races.
- **Trainers keep energy IN HAND** (Teal Dance fuel): Bug Catching Set digs 7
  for Grass Pokémon/Energy, Tera Orb fetches the ex, Energy Search/Retrieval +
  Night Stretcher recycle the {G}; draw is Cheren/Urbain/Iris (never
  shuffle-draw — Lacey/Judge would shuffle the fuel away). Lively Stadium gives
  every one of our all-Basic bodies +30 HP (240 HP Ogerpon survives Mega
  Lopunny's 230 Gale Thrust). Prime Catcher is the ACE SPEC: gust + switch as
  an item.

## Sparring partners (the live meta field)

- **`grimmsnarl`** — Marnie's Grimmsnarl ex, the deck ~64% of the ladder plays:
  4-4-4 line + Rare Candy, Punk Up self-acceleration, Shadow Bullet 180+30.
- **`lopunny`** — Mega Lopunny ex, the #1-winrate ladder archetype: Gale Thrust
  230 re-armed every turn by a switch package (Surfer/Switch/Air Balloon).
- **`mega_kanga`** — Mega Kangaskhan ex item build (~8% of ladder), kept from
  the previous iteration.

## Counter-stress partners (purpose-built to beat the ship deck)

- **`hooh_fire`** — Ethan's Ho-Oh ex: weakness ×2 hard-counter with Golden
  Flame ability acceleration and 3× Nighttime Mine.
- **`dragapult`** — Phantom Dive spread (damage counters bypass Tera bench
  protection) on a deliberately lean 9-energy build to starve Myriad.
- **`typhlosion`** — the sharpest shape: single-prize Steam Artillery
  160 (= 320 into our weakness) OHKOs everything we field for 1 prize back.

## Current numbers (search agent piloting ogerpon, sides alternated)

| Matchup | Result |
|---------|--------|
| ogerpon vs grimmsnarl | **11–1** |
| ogerpon vs lopunny | **9–3** |
| ogerpon vs mega_kanga | **9–3** |
| ogerpon vs hooh_fire (counter) | **12–0** |
| ogerpon vs dragapult (counter) | **8–4** |
| ogerpon vs typhlosion (counter) | **11–5** |

Weighted by ladder usage the meta-field results project to roughly a 85%+
expected win rate against the current field; the counter matchups say there
is no obvious deck-shaped answer to it in the pool. Note: with the plain
rules bot on BOTH sides typhlosion actually beats ogerpon ~66/34 — the
search agent flips that matchup. Watch item: if Fire archetypes appear in a
future meta pull at >5% usage, revisit a Fezandipiti ex tech (non-Fire-weak
pivot).

## Measuring

```bash
python harness.py gauntlet --games 6
python harness.py match ogerpon grimmsnarl --modeA search --games 12
python harness.py agents ogerpon --games 8      # rules vs search, same deck
```

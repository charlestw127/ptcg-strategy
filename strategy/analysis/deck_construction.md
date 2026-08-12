# The Errand Engine — deck concept and every slot's job

**Concept in one sentence:** a deck that refuels itself every turn and whose
damage does not depend on what the opponent is playing.

The template was fixed before any card was chosen: ~1/3 Pokémon that cycle
(draw abilities) and fetch (item tutor), ~2/3 items + a low energy count the
engine keeps in the right place, and colorless-only attack costs. The
optimizer chose the instantiation (see model_approach.md); this document
explains why the surviving cards work as a system.

## The engine (why the deck never runs dry)

| Cards | Per-turn contribution |
|---|---|
| 4× Mega Kangaskhan ex — *Run Errand* | +2 cards (ability, active) |
| 3-3 Dunsparce → Dudunsparce — *Run Away Draw* | +3 cards (ability), then the whole line shuffles back into the deck — the draw engine cannot be profitably KO'd and never runs out of copies |
| 4× Patrat — *Procurement* | any Item from the deck, on demand |
| 2× Chansey — *Lucky Attachment* | a second energy attachment from hand |

Five-plus cards of ability-driven value per turn, none of it costing the
supporter slot, none of it interactable by hand disruption (the classic
anti-engine plan hits a deck that rebuilds from the board). The 27-card item
suite is effectively larger than it looks because Procurement turns any item
into every item.

## The offense (why the damage is opponent-independent)

- **Mega Kangaskhan ex** (300 HP): Rapid-Fire Combo, 200 + coin-flip upside,
  for any three energy. The primary attacker is also the draw engine — the
  opponent must choose between killing the engine and racing it.
- **Bloodmoon Ursaluna ex** (260 HP): Blood Moon 240 for five colorless,
  minus one per prize the opponent has taken. This card is the anti-snowball
  clause: at three prizes taken it attacks for two energy, at four for one.
  The deck's late game gets *cheaper* exactly when it is losing — a built-in
  hedge against bad starts, bad flips, and bad matchups.
- **Hop's Snorlax** (150 HP, single prize): 140 for three — the prize-trade
  body. Against three-prize Megas the exchange runs 1-for-3 in our favor.
- **Colorless costs everywhere** mean the 6 Basic Energy are fully fungible:
  any energy powers any attacker, so no draw is dead and no matchup changes
  the deck's damage math. Energy Switch, Powerglass, and Happy-path
  attachments keep the few energies on whoever attacks next.

## The toolbox (found, not drawn)

Because Procurement fetches items on demand, single copies act like
virtual multiples: Prime Catcher (gust + self-switch, the ACE SPEC),
Powerglass (end-of-turn energy from discard), Super Potion, Night
Stretcher, Energy Retrieval. The optimizer's one accepted mutation —
2× Roto-Stick over generic search — exists because the deck runs only five
supporters: digging four cards deep for Boss's Orders or Cheren is the
cheapest way to add gust access without spending more supporter slots.

## What the optimizer rejected

- **Blissey ex core** (screened 0.21 mean): the Chansey line's setup tax and
  Return's hand-refill proved worse than Kangaskhan's unconditional draw.
- **Zangoose ex core** (0.25): Spike Draw is a weaker engine than Run
  Errand and the 200 HP body dies to everything.
- **Pure single-prize wall** (0.43 mean, 0.00 min): no closing speed — it
  loses the race against ramp decks even while winning the prize trade.
- **Energy Coin** (25% both-heads for one attachment): the template says
  "items give you energy," but the *reliable* implementations won — Energy
  Search/Retrieval to hand plus attachment abilities, not coin flips.

## Template compliance

Shipped: 20 Pokémon / 29 items (incl. tool + ACE) / 5 supporters / 6 energy —
exactly the requested 1/3 Pokémon, 2/3 items+energy shape with a low energy
count carried by a fast cycle.

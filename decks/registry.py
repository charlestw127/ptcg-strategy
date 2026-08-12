"""Named 60-card decks + a legality validator, all grounded in the engine pool.

Each deck is a list of ``(card_id, count)`` rows for readability; ``expand()``
turns one into the flat 60-id list the engine wants. ``validate()`` enforces the
construction rules so a typo can't ship an illegal deck (an illegal deck = an
instant loss at the selection step).

Run ``python -m decks.registry`` (from the repo root) to validate every deck and
write its ``.csv`` next to this file.
"""

from __future__ import annotations

import os
import sys

# Make the repo root importable whether run as a module or a script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ptcglib import carddata as cd  # noqa: E402


# ── Deck definitions: (card_id, count) ──────────────────────────────────────
# "The Errand Engine" (cycle) — THE SHIP DECK, found by decks/optimize.py:
# a self-cycling colorless item engine (user template: ~1/3 Pokémon, ~2/3
# items/energy, low energy count), hill-climbed against the 7-theme gauntlet
# under a MAXIMIN objective (maximize the WORST matchup winrate).
# Final eval (search agent, 2 blocks x 8 games x 7 themes): min 56%, mean 70%,
# positive vs all seven themes; block A 69.6% == block B 69.6%; seats 68/71%.
CYCLE = [
    # Pokémon (20) — they draw, fetch, and attack for colorless
    (756, 4),   # Mega Kangaskhan ex — Run Errand: draw 2/turn; 200+ for CCC
    (626, 4),   # Patrat             — Procurement: fetch any Item
    (65, 3),    # Dunsparce
    (66, 3),    # Dudunsparce        — Run Away Draw: draw 3, self-recycle
    (304, 2),   # Hop's Snorlax      — single-prize 140 body
    (44, 2),    # Bloodmoon Ursaluna ex — 240; costs 1 less per opp prize taken
    (124, 2),   # Chansey            — Lucky Attachment: extra hand-attach
    # Items (29, incl. tool + ACE SPEC)
    (1086, 4),  # Buddy-Buddy Poffin — benches Patrat/Dunsparce
    (1121, 3),  # Ultra Ball
    (1122, 3),  # Pokégear 3.0
    (1119, 3),  # Energy Search
    (1077, 2),  # Roto-Stick         — the optimizer's find: digs the supporters
    (1152, 2),  # Poké Pad
    (1118, 2),  # Energy Retrieval
    (1116, 2),  # Energy Switch      — moves the few energies to the attacker
    (1097, 2),  # Night Stretcher
    (1112, 2),  # Super Potion
    (1084, 2),  # Boxed Order        — played last (ends_turn policy rule)
    (1163, 1),  # Powerglass (tool)
    (1088, 1),  # Prime Catcher (ACE SPEC)
    # Supporters (5) — the abilities are the draw engine
    (1224, 2),  # Cheren
    (1236, 1),  # Urbain
    (1182, 2),  # Boss's Orders
    # Energy (6) — any one type: every attack cost in the deck is colorless
    (5, 6),     # Basic {P} Energy
]

# "Teal Mask Ogerpon ex" — the previous (counter-meta) ship deck, kept as a
# gauntlet member: it embodies the energy-scaling theme.
# (2026-07-31 board: Marnie's Grimmsnarl ex is 64% of the field and GRASS-WEAK).
#   * Teal Mask Ogerpon ex (96): Basic 210 HP Tera. Ability "Teal Dance" — every
#     copy, every turn: attach a Basic {G} from hand to itself AND draw a card.
#     Myriad Leaf Shower {G}{G}{G}: 30 + 30 for EACH energy on both actives —
#     with weakness that one-shots a loaded Grimmsnarl (320 HP).
#   * Baby Ogerpon (349/95, 4 combined by name): Grass Kagura is turn-1 energy
#     acceleration; Ogre's Hammer 120 / Ogre Comeback are single-prize attacks.
#   * Tapu Bulu (920): single-prize 220-damage hammer for the 300+ HP Megas
#     (Kangaskhan / Lopunny) that Myriad struggles to one-shot.
#   * Engine: every draw keeps energy IN HAND (no shuffle-draw supporters —
#     Teal Dance feeds on the stockpile). Bug Catching Set digs for both halves;
#     Energy Search/Retrieval + Night Stretcher keep the {G} flowing back.
#   * All 10 Pokémon are Basic: no evolution draws to brick a heuristic bot.
OGERPON = [
    # Pokémon (10)
    (96, 4),    # Teal Mask Ogerpon ex — Teal Dance engine + Myriad Leaf Shower
    (349, 3),   # Teal Mask Ogerpon    — Grass Kagura accel / Ogre's Hammer 120
    (95, 1),    # Teal Mask Ogerpon    — Mountain Stroll / Ogre Comeback (bench-scaling)
    (920, 2),   # Tapu Bulu            — Wood Hammer 220, single prize (anti-Mega)
    # Items (18)
    (1094, 4),  # Bug Catching Set     — top 7: any 2 of {G} Pokémon / {G} Energy
    (1127, 3),  # Tera Orb             — search the deck for Ogerpon ex directly
    (1121, 2),  # Ultra Ball           — any Pokémon (discarded {G} comes back)
    (1119, 3),  # Energy Search        — a Basic Energy from deck to HAND (Teal Dance fuel)
    (1118, 2),  # Energy Retrieval     — 2 Basic Energy discard -> hand
    (1097, 2),  # Night Stretcher      — Pokémon or Basic Energy discard -> hand
    (1123, 1),  # Switch               — reset a damaged active
    (1088, 1),  # Prime Catcher (ACE SPEC) — gust + self-switch as an Item
    # Tools (1)
    (1163, 1),  # Powerglass           — end of turn: attach {G} from discard to active
    # Supporters (13)
    (1224, 4),  # Cheren               — draw 3 (keeps the energy stockpile)
    (1236, 4),  # Urbain               — draw 3 (second "draw 3" name)
    (1208, 2),  # Iris's Fighting Spirit — discard 1, draw to 6 (no shuffle-away)
    (1182, 3),  # Boss's Orders        — gust
    # Stadium (2)
    (1251, 2),  # Lively Stadium       — +30 HP to every Basic (our WHOLE deck)
    # Energy (16) — energy is also draw (Teal Dance) and damage (Myriad)
    (1, 16),    # Basic {G} Energy
]

# "Marnie's Grimmsnarl ex" — SPARRING PARTNER: the deck 64% of the ladder plays.
#   * Punk Up (on evolve): search deck for up to 5 Basic {D} and attach them.
#   * Shadow Bullet {D}{D}: 180 + 30 bench snipe.
GRIMMSNARL = [
    # Pokémon (16)
    (646, 4),   # Marnie's Impidimp
    (647, 4),   # Marnie's Morgrem
    (648, 4),   # Marnie's Grimmsnarl ex — Punk Up / Shadow Bullet
    (649, 2),   # Marnie's Morpeko       — free-retreat lead; scales with {D}
    (644, 1),   # Marnie's Scraggy
    (645, 1),   # Marnie's Scrafty       — single-prize Wild Tackle 160
    # Items (14)
    (1086, 4),  # Buddy-Buddy Poffin     — benches the 70 HP basics
    (1121, 4),  # Ultra Ball
    (1079, 3),  # Rare Candy             — Impidimp -> Grimmsnarl (Punk Up still triggers)
    (1097, 2),  # Night Stretcher
    (1125, 1),  # Master Ball (ACE SPEC) — unconditional Pokémon search
    # Stadium (3)
    (1259, 3),  # Spikemuth Gym          — per-turn: search a Marnie's Pokémon
    # Supporters (14)
    (1224, 4),  # Cheren
    (1236, 4),  # Urbain
    (1199, 2),  # Lacey
    (1182, 2),  # Boss's Orders
    (1195, 2),  # Janine's Secret Art    — attach {D} from deck to 2 {D} Pokémon
    # Energy (13)
    (7, 13),    # Basic {D} Energy
]

# "Mega Lopunny ex" — SPARRING PARTNER: the #1-winrate ladder archetype (64%).
#   * Gale Thrust {C}: 60 + 170 if it moved bench -> active this turn (the switch
#     package makes that happen every turn); Spiky Hopper {C}{C} 160 fallback.
LOPUNNY = [
    # Pokémon (12)
    (758, 4),   # Buneary
    (849, 4),   # Mega Lopunny ex      — 330 HP; Gale Thrust 230 on switch-in
    (304, 4),   # Hop's Snorlax        — single-prize 140+30 (Extra Helpings)
    # Items (17)
    (1086, 4),  # Buddy-Buddy Poffin   — benches Buneary
    (1145, 4),  # Mega Signal          — fetch the Mega ex
    (1102, 4),  # Dusk Ball            — bottom 7: any Pokémon, no cost
    (1123, 4),  # Switch               — arms Gale Thrust
    (1088, 1),  # Prime Catcher (ACE SPEC) — gust + self-switch
    # Tools (4)
    (1174, 4),  # Air Balloon          — free retreat = free Gale Thrust re-arm
    # Supporters (16)
    (1203, 4),  # Surfer               — switch + draw to 5 in one card
    (1224, 4),  # Cheren
    (1236, 3),  # Urbain
    (1182, 3),  # Boss's Orders
    (1189, 2),  # Salvatore            — evolve Buneary straight from the deck
    # Stadium (3)
    (1267, 3),  # Lumiose City         — bench a Basic from deck each turn
    # Energy (8) — all costs are colorless; any one type works
    (6, 8),     # Basic {F} Energy
]

# "Mega Kangaskhan" — SPARRING PARTNER (kept from the previous iteration; it is
# also ~8% of the live ladder). Mega Kangaskhan ex is a
# Basic 300-HP wall that survives most one-shots, hits 200 with a colorless cost
# (so any energy + Energy Coin fuels it), and its "Run Errand" Ability draws 2
# every turn — a built-in engine that *cycles through items fast*, exactly the
# requested style. Hop's Snorlax is a single-prize backup so we aren't relying
# only on a 3-prize attacker. Patrat is the literal find-item Pokémon.
MEGA_KANGA = [
    # Pokémon (10)
    (756, 4),   # Mega Kangaskhan ex — Basic {C} 300 HP, Rapid-Fire Combo 200+, draw 2
    (304, 2),   # Hop's Snorlax      — Basic {C}, Dynamic Press 140 (single prize)
    (626, 4),   # Patrat             — Procurement: search deck for an Item
    # Items (28)
    (1135, 4),  # Energy Coin        — attach a Basic Energy from the deck
    (1116, 2),  # Energy Switch      — move Basic Energy onto the attacker
    (1121, 4),  # Ultra Ball         — search any Pokémon
    (1152, 2),  # Poké Pad           — search a non-rule-box Pokémon (Snorlax/Patrat)
    (1086, 3),  # Buddy-Buddy Poffin — bench Basics <=70 HP (Patrat)
    (1084, 3),  # Boxed Order        — search 2 Item cards (cycle items)
    (1112, 2),  # Super Potion       — heal 60 to keep the wall alive
    (1097, 3),  # Night Stretcher    — recover a Pokémon / Basic Energy
    (1118, 2),  # Energy Retrieval   — 2 Basic Energy from discard to hand
    (1119, 3),  # Energy Search      — a Basic Energy from deck to hand
    (1088, 1),  # Prime Catcher (ACE SPEC) — gust + switch
    # Supporters (15)
    (1224, 4),  # Cheren             — draw 3
    (1236, 2),  # Urbain             — draw 3
    (1213, 2),  # Judge              — both shuffle hand, draw 4
    (1182, 3),  # Boss's Orders      — gust
    (1199, 2),  # Lacey              — shuffle hand, draw 4
    (1227, 2),  # Lillie's Determination — shuffle hand, draw 6
    # Energy (6) — deliberately tiny; the item suite + Run Errand do the work.
    # Measured best at 6 (82% vs the meta field) — lower than 7 and stronger.
    (5, 6),     # Basic {P} Energy (any single type works for a colorless attacker)
]

# "Mega Starmie ex" (the meta "Wally's Compassion / Mega Signal" archetype).
# "Ethan's Ho-Oh ex" — COUNTER-STRESS PARTNER: the strongest anti-Ogerpon deck
# we could build (Fire weakness x2 OHKOs our whole board; Golden Flame ability
# accelerates from hand; Nighttime Mine taxes Tera attacks + strips our stadium).
HOOH_FIRE = [
    # Pokémon (14)
    (357, 4),   # Ethan's Ho-Oh ex     — Golden Flame accel; Shining Feathers
    (352, 3),   # Ethan's Cyndaquil
    (353, 3),   # Ethan's Quilava      — tutors Ethan's Adventure every turn
    (354, 2),   # Ethan's Typhlosion   — single-prize 160 (320 into weakness)
    (791, 2),   # Moltres              — cheap anti-ex tech
    # Items (9)
    (1121, 3),  # Ultra Ball
    (1097, 2),  # Night Stretcher
    (1118, 3),  # Energy Retrieval
    (1126, 1),  # Precious Trolley (ACE SPEC) — bench everything at once
    # Supporters (14)
    (1215, 4),  # Ethan's Adventure    — 3x Ethan's Pokémon / {R} energy to hand
    (1224, 4),  # Cheren
    (1236, 4),  # Urbain
    (1232, 2),  # Firebreather         — up to 7 {R} energy to hand
    # (Boss's Orders included below with stadium)
    (1182, 4),  # Boss's Orders
    # Stadium (3)
    (1266, 3),  # Nighttime Mine       — Tera attacks cost +1 (one-sided vs us)
    # Energy (16)
    (2, 16),    # Basic {R} Energy
]

# "Dragapult ex" — COUNTER-STRESS PARTNER: spread counters bypass Tera bench
# protection; deliberately runs lean energy to starve Myriad Leaf Shower.
DRAGAPULT = [
    # Pokémon (12)
    (119, 4),   # Dreepy
    (120, 4),   # Drakloak             — Recon Directive
    (121, 3),   # Dragapult ex         — Phantom Dive 200 + 6 counters
    (140, 1),   # Fezandipiti ex       — Flip the Script draw
    # Items (24)
    (1086, 4),  # Buddy-Buddy Poffin
    (1079, 4),  # Rare Candy
    (1127, 4),  # Tera Orb
    (1152, 3),  # Poké Pad
    (1097, 3),  # Night Stretcher
    (1119, 2),  # Energy Search
    (1082, 1),  # Hyper Aroma (ACE SPEC)
    (1122, 3),  # Pokégear 3.0
    # Supporters (15)
    (1224, 4),  # Cheren
    (1236, 4),  # Urbain
    (1182, 4),  # Boss's Orders
    (1198, 3),  # Crispin              — dual-color energy fixer
    # Energy (9) — lean on purpose: starves our Myriad scaling
    (5, 5),     # Basic {P} Energy
    (2, 4),     # Basic {R} Energy
]

# "Ethan's Typhlosion" — COUNTER-STRESS PARTNER: the sharpest anti-Ogerpon
# shape found — a SINGLE-PRIZE Fire attacker (Steam Artillery 160 = 320 into
# our weakness OHKOs everything we field) backed by Ho-Oh's Golden Flame accel
# and Quilava's per-turn supporter tutor. Its builder measured 65.8% vs our
# list with the rules bot on both sides.
TYPHLOSION = [
    # Pokémon (15)
    (352, 4),   # Ethan's Cyndaquil
    (353, 4),   # Ethan's Quilava      — tutors Ethan's Adventure every turn
    (354, 4),   # Ethan's Typhlosion   — single-prize 160 (320 into weakness)
    (357, 3),   # Ethan's Ho-Oh ex     — Golden Flame accel + 230 HP wall
    # Items (14)
    (1086, 4),  # Buddy-Buddy Poffin
    (1152, 3),  # Poké Pad
    (1121, 2),  # Ultra Ball
    (1097, 3),  # Night Stretcher
    (1123, 1),  # Switch
    (1088, 1),  # Prime Catcher (ACE SPEC)
    # Tools (1)
    (1163, 1),  # Powerglass
    # Supporters (14)
    (1215, 4),  # Ethan's Adventure
    (1224, 4),  # Cheren
    (1236, 3),  # Urbain
    (1182, 3),  # Boss's Orders
    # Energy (16)
    (2, 16),    # Basic {R} Energy
]

DECKS = {
    "cycle": CYCLE,
    "ogerpon": OGERPON,
    "grimmsnarl": GRIMMSNARL,
    "lopunny": LOPUNNY,
    "mega_kanga": MEGA_KANGA,
    "hooh_fire": HOOH_FIRE,
    "dragapult": DRAGAPULT,
    "typhlosion": TYPHLOSION,
}


# ── helpers ─────────────────────────────────────────────────────────────────
def expand(rows) -> list:
    out = []
    for cid, n in rows:
        out.extend([cid] * n)
    return out


def validate(rows):
    """Return (ok, [problems]). Enforces the deck-construction rules."""
    problems = []
    flat = expand(rows)
    if len(flat) != 60:
        problems.append(f"deck has {len(flat)} cards, must be exactly 60")

    ace = 0
    basics = 0
    by_name = {}
    for cid, n in rows:
        c = cd.card(cid)
        if c is None:
            problems.append(f"card id {cid} is not in the engine pool")
            continue
        if n < 1:
            problems.append(f"{cd.name_of(cid)} ({cid}) has count {n}")
        # 4-copy limit is by NAME (different prints share it), basic energy exempt.
        if not cd.is_basic_energy(cid):
            by_name[cd.name_of(cid)] = by_name.get(cd.name_of(cid), 0) + n
        if getattr(c, "aceSpec", False):
            ace += n
        if cd.is_basic_pokemon(cid):
            basics += n
    for nm, n in by_name.items():
        if n > 4:
            problems.append(f"{n}x '{nm}' exceeds the 4-copy limit")
    if ace > 1:
        problems.append(f"{ace} ACE SPEC cards — at most 1 is allowed")
    if basics < 1:
        problems.append("no Basic Pokémon — deck would mulligan forever")

    # Duplicate rows for the same id are easy to introduce by hand.
    seen = {}
    for cid, n in rows:
        seen[cid] = seen.get(cid, 0) + 1
    dupes = [cid for cid, k in seen.items() if k > 1]
    if dupes:
        problems.append(f"card ids listed on multiple rows: {dupes}")

    return (not problems), problems


def write_csv(name, rows, out_dir=None):
    out_dir = out_dir or os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(out_dir, f"{name}.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(str(c) for c in expand(rows)) + "\n")
    return path


def _group_of(cid) -> str:
    if cd.is_pokemon(cid):
        return "Pokémon"
    if cd.is_item(cid):
        return "Item"
    if cd.is_tool(cid):
        return "Tool"
    if cd.is_supporter(cid):
        return "Supporter"
    if cd.is_stadium(cid):
        return "Stadium"
    if cd.is_energy(cid):
        return "Energy"
    return "Other"


def summary(rows) -> str:
    """A readable, type-grouped decklist (counts of each card)."""
    totals = {}
    for cid, n in rows:
        g = _group_of(cid)
        totals[g] = totals.get(g, 0) + n
    lines = []
    for g in ("Pokémon", "Item", "Tool", "Supporter", "Stadium", "Energy", "Other"):
        if g not in totals:
            continue
        lines.append(f"  {g} ({totals[g]})")
        for cid, n in rows:
            if _group_of(cid) == g:
                ace = " [ACE SPEC]" if getattr(cd.card(cid), "aceSpec", False) else ""
                lines.append(f"    {n}x {cd.name_of(cid)} ({cid}){ace}")
    return "\n".join(lines)


if __name__ == "__main__":
    all_ok = True
    for name, rows in DECKS.items():
        ok, problems = validate(rows)
        print(f"=== {name} ===")
        print(summary(rows))
        if ok:
            path = write_csv(name, rows)
            print(f"  OK — wrote {path}")
        else:
            all_ok = False
            print("  INVALID:")
            for p in problems:
                print("   -", p)
        print()
    sys.exit(0 if all_ok else 1)

"""Deck-space optimizer: search the card pool for the most matchup-ROBUST deck.

The thesis (fixed template, not searched): a self-cycling colorless item
engine — about 1/3 Pokémon (draw / item-fetch / attacker bodies whose attacks
cost only colorless), about 2/3 trainers + a LOW energy count that the item
suite and energy-moving abilities keep in the right place.

What IS searched: which instantiation of that template — attacker core, cycle
package, item suite counts, ACE SPEC, energy count — survives best against a
7-theme gauntlet (evolution self-accel, switch aggro, coin-flip tank, fire
aggro, spread/starve, single-prize race, energy-scaling).

Objective: MAXIMIN — maximize the WORST matchup winrate, tiebreak on the mean.
A deck that is 55% against everything beats a deck that is 90/90/90/30: the
goal is no bad matchup, not a tall average.

Usage (from the repo root):
    python -m decks.optimize screen  --games 4      # rank the seed decks
    python -m decks.optimize refine  --games 4 --steps 14   # hill-climb best seed
    python -m decks.optimize final   --games 12     # deep eval (search agent)

Every evaluation is appended to decks/opt_log.jsonl for analysis/figures.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from decks import registry  # noqa: E402
from decks.registry import expand, validate, write_csv  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "opt_log.jsonl")
BEST = os.path.join(HERE, "opt_best.json")

# The 7-theme gauntlet every candidate must survive.
GAUNTLET = ["grimmsnarl", "lopunny", "mega_kanga", "hooh_fire",
            "dragapult", "typhlosion", "ogerpon"]

# ── the shared trainer/energy chassis (searched via count mutations) ─────────
CHASSIS = [
    (1086, 4),  # Buddy-Buddy Poffin — benches Patrat/Dunsparce (≤70 HP)
    (1121, 3),  # Ultra Ball
    (1152, 2),  # Poké Pad
    (1102, 2),  # Dusk Ball
    (1122, 3),  # Pokégear 3.0
    (1119, 3),  # Energy Search
    (1118, 2),  # Energy Retrieval
    (1116, 2),  # Energy Switch — moves the few energies onto whoever attacks
    (1097, 2),  # Night Stretcher
    (1112, 2),  # Super Potion
    (1163, 1),  # Powerglass (tool)
    (1088, 1),  # Prime Catcher [ACE SPEC]
    (1084, 2),  # Boxed Order — played last ("ends_turn" policy rule)
    (1224, 2),  # Cheren
    (1236, 1),  # Urbain
    (1182, 2),  # Boss's Orders
    (5, 6),     # Basic {P} Energy (any one type; all attack costs are colorless)
]

# ── seed Pokémon cores (each 20 Pokémon; chassis fills the other 40) ─────────
# Every seed is now prize-disciplined: the opponent must land at least four
# knockouts. The v2 run's Kangaskhan core (two KOs = game over) is retained
# only as a documented control, and template_ok() now rejects it.
SEEDS = {
    # One Basic line, two evolutions with different jobs: Dunsparce becomes
    # either the 270 HP attacker or the draw engine, decided on the board.
    "dunsparce_toolbox": [
        (65, 4),    # Dunsparce         — 60 HP, retreat 0, Poffin-searchable
        (306, 4),   # Dudunsparce ex    — 270 HP; Tenacious Tail 60x opposing ex for ONE energy
        (66, 3),    # Dudunsparce       — Run Away Draw 3/turn, self-recycling
        (626, 4),   # Patrat            — Procurement: fetch any Item
        (304, 3),   # Hop's Snorlax     — single-prize 170
        (174, 2),   # Fan Rotom         — Fan Call: turn-1 fetch 3 {C} Pokémon
    ],
    # No evolution tax at all: every attacker is a Basic.
    "bouffalant_basics": [
        (631, 4),   # Bouffalant ex     — 220 HP, takes 30 less; 200 vs an ex
        (626, 4),   # Patrat
        (65, 3),    # Dunsparce
        (66, 3),    # Dudunsparce
        (304, 3),   # Hop's Snorlax
        (1072, 2),  # Snorlax           — 160 HP; Gormandizer self-accel
        (174, 1),   # Fan Rotom
    ],
    # The anti-ex prize-race build: single-prize bodies that hit ex for 180.
    "meowscarada_race": [
        (922, 4),   # Sprigatito
        (923, 3),   # Floragato
        (924, 3),   # Meowscarada       — 180 vs ex for two colorless, 1 prize
        (626, 4),   # Patrat
        (65, 3),    # Dunsparce
        (66, 3),    # Dudunsparce
    ],
    # Control: the v2 shape with the prize liability removed (Ursaluna is the
    # only multi-prize body) — tests whether power or prize economy mattered.
    "ursaluna_control": [
        (44, 3),    # Bloodmoon Ursaluna ex — 240; cost shrinks as we fall behind
        (626, 4),   # Patrat
        (65, 3),    # Dunsparce
        (66, 3),    # Dudunsparce
        (304, 3),   # Hop's Snorlax
        (1072, 2),  # Snorlax
        (174, 2),   # Fan Rotom
    ],
}

# ── mutation pools (role-preserving substitutions) ───────────────────────────
ATTACKER_POOL = [306, 631, 44, 304, 1072, 233, 1010, 924, 1074]
CYCLE_POOL = [626, 65, 66, 174, 124, 50]
ITEM_SWAPS = {
    1119: [1135, 1118], 1135: [1119], 1121: [1102, 1152], 1102: [1121, 1077],
    1122: [1077], 1112: [1117, 1147], 1084: [1119, 1122],
}
ACE_SWAPS = [1088, 1125, 1126, 1093]
# evolution -> the basic it needs in play (mutations must keep both)
PAIRED = {66: 65, 306: 65, 1074: 1073, 924: 923, 923: 922}


def _rows_to_dict(rows):
    d = {}
    for cid, n in rows:
        d[cid] = d.get(cid, 0) + n
    return d


def _dict_to_rows(d):
    return [(cid, n) for cid, n in sorted(d.items()) if n > 0]


def kos_to_lose(rows) -> int:
    """Worst case: how many of OUR Pokémon the opponent must KO for 6 prizes.

    This is the guard that the first optimization run lacked. A deck whose
    engine is a 3-prize body dies to two knockouts — our own sparring pilot
    never punished that, but ladder opponents do (the v2 deck rated 218).
    """
    from ptcglib import carddata as cd
    flat = expand(rows)
    pk = sorted((c for c in flat if cd.is_pokemon(c)), key=cd.prizes_for, reverse=True)
    taken, kos = 0, 0
    for c in pk:
        if taken >= 6:
            break
        taken += cd.prizes_for(c)
        kos += 1
    return kos


def template_ok(rows) -> bool:
    """The user-fixed template: ~1/3 Pokémon, low energy, enough basics —
    plus a hard prize-economy floor."""
    from ptcglib import carddata as cd
    flat = expand(rows)
    if len(flat) != 60:
        return False
    pkm = sum(1 for c in flat if cd.is_pokemon(c))
    eng = sum(1 for c in flat if cd.is_basic_energy(c))
    basics = sum(1 for c in flat if cd.is_basic_pokemon(c))
    if not (18 <= pkm <= 21 and 5 <= eng <= 8 and basics >= 10):
        return False
    if kos_to_lose(rows) < 3:
        # The v2 deck lost to TWO knockouts (4x Mega Kangaskhan ex, 3 prizes
        # each) and rated 218 on the ladder. Three is the meta standard and the
        # floor here; the objective still prefers more.
        return False
    # every evolution needs its basic present
    d = _rows_to_dict(rows)
    for evo, base in PAIRED.items():
        if d.get(evo, 0) > 0 and d.get(base, 0) == 0:
            return False
    ok, _ = validate(rows)
    return ok


def seed_deck(name) -> list:
    return SEEDS[name] + CHASSIS


# ── evaluation ───────────────────────────────────────────────────────────────
def evaluate(rows, games=4, mode="rules", tag="cand"):
    """Play `games` per gauntlet matchup; return per-matchup and maximin stats."""
    import harness
    write_csv("_cand", rows)
    per = {}
    for opp in GAUNTLET:
        w, l, dr = harness.match("_cand", opp, mode, "rules", games, quiet=True)
        per[opp] = [w, l, dr]
    wrs = [w / max(1, w + l) for w, l, _ in per.values()]
    result = {
        "tag": tag, "time": time.time(), "games_per": games, "mode": mode,
        "deck": _rows_to_dict(rows), "per_matchup": per,
        "min_wr": min(wrs), "mean_wr": sum(wrs) / len(wrs),
    }
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(result) + "\n")
    return result


def score(result):
    return (result["min_wr"], result["mean_wr"])


# ── mutations ────────────────────────────────────────────────────────────────
def mutate(rows, rng):
    """One random, template-preserving edit. Returns new rows or None."""
    from ptcglib import carddata as cd
    d = dict(_rows_to_dict(rows))
    op = rng.choice(["shift", "sub_attacker", "sub_item", "ace", "energy"])

    def same_class(cid):
        if cd.is_pokemon(cid):
            return "pkm"
        if cd.is_basic_energy(cid):
            return "eng"
        return "trn"

    if op == "shift":  # move one copy between two cards of the same class
        ids = [c for c in d if d[c] > 0]
        a = rng.choice(ids)
        pool = [c for c in ids if c != a and same_class(c) == same_class(a)]
        if not pool:
            return None
        b = rng.choice(pool)
        d[a] -= 1
        d[b] += 1
    elif op == "sub_attacker":  # swap an attacker for an unused pool attacker
        cur = [c for c in d if c in ATTACKER_POOL and d[c] > 0]
        new = [c for c in ATTACKER_POOL if d.get(c, 0) == 0]
        if not cur or not new:
            return None
        a, b = rng.choice(cur), rng.choice(new)
        d[b] = d.pop(a)
        if b in PAIRED and d.get(PAIRED[b], 0) == 0:
            return None  # would need its basic; reject rather than reshape
    elif op == "sub_item":
        cur = [c for c in d if c in ITEM_SWAPS and d[c] > 0]
        if not cur:
            return None
        a = rng.choice(cur)
        b = rng.choice(ITEM_SWAPS[a])
        d[b] = d.get(b, 0) + d.pop(a)
    elif op == "ace":
        cur = [c for c in d if c in ACE_SWAPS and d[c] > 0]
        new = [c for c in ACE_SWAPS if d.get(c, 0) == 0]
        if not cur or not new:
            return None
        d[rng.choice(new)] = d.pop(rng.choice(cur))
    elif op == "energy":  # trade an energy for a draw item (or back)
        eng = next((c for c in d if c in (1, 2, 3, 4, 5, 6, 7, 8)), None)
        if eng is None:
            return None
        if rng.random() < 0.5 and d[eng] > 5:
            d[eng] -= 1
            d[1122] = d.get(1122, 0) + 1
        elif d.get(1122, 0) > 0:
            d[eng] += 1
            d[1122] -= 1
        else:
            return None

    out = _dict_to_rows(d)
    return out if template_ok(out) else None


# ── stages ───────────────────────────────────────────────────────────────────
def stage_screen(games):
    print(f"SCREEN: {len(SEEDS)} seeds x {len(GAUNTLET)} matchups x {games} games")
    results = {}
    for name in SEEDS:
        rows = seed_deck(name)
        assert template_ok(rows), f"seed {name} violates the template"
        r = evaluate(rows, games, tag=f"seed:{name}")
        results[name] = r
        print(f"  {name:>18}  min {r['min_wr']:.2f}  mean {r['mean_wr']:.2f}  "
              f"{ {k: v[:2] for k, v in r['per_matchup'].items()} }", flush=True)
    best = max(results, key=lambda n: score(results[n]))
    json.dump({"stage": "screen", "best": best, "rows": seed_deck(best),
               "result": results[best]}, open(BEST, "w"), indent=1)
    print(f"BEST SEED: {best}")


def stage_refine(games, steps, seed_rng=7):
    state = json.load(open(BEST))
    rows = [tuple(r) for r in state["rows"]]
    inc = state["result"]
    rng = random.Random(seed_rng)
    print(f"REFINE from {state['best']}: min {inc['min_wr']:.2f} mean {inc['mean_wr']:.2f}")
    accepted = 0
    for step in range(steps):
        cand = None
        for _ in range(40):
            cand = mutate(rows, rng)
            if cand is not None:
                break
        if cand is None:
            continue
        r = evaluate(cand, games, tag=f"refine:{step}")
        if score(r) > score(inc):
            rows, inc, accepted = cand, r, accepted + 1
            print(f"  step {step}: ACCEPT  min {r['min_wr']:.2f} mean {r['mean_wr']:.2f}")
        else:
            print(f"  step {step}: reject  min {r['min_wr']:.2f} mean {r['mean_wr']:.2f}")
        json.dump({"stage": "refine", "best": state["best"], "rows": rows,
                   "result": inc}, open(BEST, "w"), indent=1)
    print(f"REFINE done: {accepted}/{steps} accepted; "
          f"min {inc['min_wr']:.2f} mean {inc['mean_wr']:.2f}")


def stage_final(games, blocks=2):
    """Deep eval with the SHIP agent (search), recorded per game.

    Runs `blocks` independent repeats of `games` per matchup with strict seat
    alternation, logging every game's (block, opponent, seat, result) — the
    raw material for the consistency / seat-split analysis.
    """
    import harness
    state = json.load(open(BEST))
    rows = [tuple(r) for r in state["rows"]]
    write_csv("cycle", rows)
    print(f"FINAL eval (search agent, {blocks} blocks x {games} games/matchup)")
    cand = harness.load_deck("cycle")
    records = []
    for block in range(blocks):
        for opp in GAUNTLET:
            od = harness.load_deck(opp)
            for g in range(games):
                if g % 2 == 0:  # we sit seat 0 (may go first or second by coin)
                    res = harness.play_game(cand, "search", od, "rules")
                    win = 1 if res == 0 else 0 if res == 1 else -1
                    seat = 0
                else:
                    res = harness.play_game(od, "rules", cand, "search")
                    win = 1 if res == 1 else 0 if res == 0 else -1
                    seat = 1
                records.append({"block": block, "opp": opp, "seat": seat, "win": win})
                print(f"  b{block} {opp:>12} g{g + 1}: {'W' if win == 1 else 'L' if win == 0 else 'D'}",
                      flush=True)
    out = {"tag": "final_detail", "time": time.time(), "games_per": games,
           "blocks": blocks, "deck": _rows_to_dict(rows), "records": records}
    with open(os.path.join(HERE, "consistency_log.json"), "w", encoding="utf-8") as f:
        json.dump(out, f)
    # roll up into the standard log format too
    per = {}
    for opp in GAUNTLET:
        w = sum(1 for r in records if r["opp"] == opp and r["win"] == 1)
        l = sum(1 for r in records if r["opp"] == opp and r["win"] == 0)
        dr = sum(1 for r in records if r["opp"] == opp and r["win"] == -1)
        per[opp] = [w, l, dr]
        print(f"  vs {opp:>12}: {w}-{l}" + (f" ({dr} draws)" if dr else ""))
    wrs = [w / max(1, w + l) for w, l, _ in per.values()]
    result = {"tag": "final", "time": time.time(), "games_per": games * blocks,
              "mode": "search", "deck": _rows_to_dict(rows), "per_matchup": per,
              "min_wr": min(wrs), "mean_wr": sum(wrs) / len(wrs)}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(result) + "\n")
    print(f"  MIN {result['min_wr']:.2f}  MEAN {result['mean_wr']:.2f}")
    print(f"wrote final deck -> {os.path.join(HERE, 'cycle.csv')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["screen", "refine", "final"])
    ap.add_argument("--games", type=int, default=4)
    ap.add_argument("--steps", type=int, default=14)
    ap.add_argument("--blocks", type=int, default=2)
    args = ap.parse_args()
    if args.stage == "screen":
        stage_screen(args.games)
    elif args.stage == "refine":
        stage_refine(args.games, args.steps)
    else:
        stage_final(args.games, args.blocks)


if __name__ == "__main__":
    main()

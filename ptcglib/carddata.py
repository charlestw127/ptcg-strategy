"""Engine-grounded card/attack tables and a deck-agnostic feature layer.

Everything the policy needs to understand *any* deck is derived here from the
real engine data (``all_card_data`` / ``all_attack``) rather than hardcoded for
one archetype. The module is import-safe: if the engine isn't available it
degrades to empty tables so an agent can still return legal fallback moves.
"""

from __future__ import annotations

import re
from functools import lru_cache

# ── Engine imports (guarded) ────────────────────────────────────────────────
try:
    from cg.api import (
        CardType,
        EnergyType,
        all_attack,
        all_card_data,
    )
    _ENGINE_OK = True
except Exception:  # pragma: no cover - only when cg/ is missing
    _ENGINE_OK = False

    class CardType:  # minimal stand-ins so references don't explode
        POKEMON = 0
        ITEM = 1
        TOOL = 2
        SUPPORTER = 3
        STADIUM = 4
        BASIC_ENERGY = 5
        SPECIAL_ENERGY = 6

    class EnergyType:
        COLORLESS = 0


# Basic energy card ids are the same integers as the EnergyType enum (1..8 here,
# COLORLESS=0 is never a real card). Used to recognise energy without name lookup.
BASIC_ENERGY_IDS = {1, 2, 3, 4, 5, 6, 7, 8}

_ENERGY_NAMES = {
    0: "COLORLESS", 1: "GRASS", 2: "FIRE", 3: "WATER", 4: "LIGHTNING",
    5: "PSYCHIC", 6: "FIGHTING", 7: "DARKNESS", 8: "METAL", 9: "DRAGON",
    10: "RAINBOW", 11: "TEAM_ROCKET",
}


def energy_name(e) -> str:
    """Normalise an EnergyType (enum/int/None) to its uppercase name."""
    if e is None:
        return ""
    try:
        return e.name
    except Exception:
        return _ENERGY_NAMES.get(int(e), str(e))


def _build_tables():
    cards, attacks = {}, {}
    if _ENGINE_OK:
        try:
            cards = {c.cardId: c for c in all_card_data()}
        except Exception:
            cards = {}
        try:
            attacks = {a.attackId: a for a in all_attack()}
        except Exception:
            attacks = {}
    return cards, attacks


CARD_TABLE, ATTACK_TABLE = _build_tables()


# ── Per-card queries (all defensive: unknown id -> harmless default) ─────────
def card(card_id):
    return CARD_TABLE.get(card_id)


def card_type(card_id):
    c = CARD_TABLE.get(card_id)
    return c.cardType if c is not None else None


def is_pokemon(card_id) -> bool:
    return card_type(card_id) == CardType.POKEMON


def is_basic_energy(card_id) -> bool:
    return card_id in BASIC_ENERGY_IDS or card_type(card_id) == CardType.BASIC_ENERGY


def is_energy(card_id) -> bool:
    return card_type(card_id) in (CardType.BASIC_ENERGY, CardType.SPECIAL_ENERGY) \
        or card_id in BASIC_ENERGY_IDS


def is_supporter(card_id) -> bool:
    return card_type(card_id) == CardType.SUPPORTER


def is_item(card_id) -> bool:
    return card_type(card_id) == CardType.ITEM


def is_tool(card_id) -> bool:
    return card_type(card_id) == CardType.TOOL


def is_stadium(card_id) -> bool:
    return card_type(card_id) == CardType.STADIUM


def is_basic_pokemon(card_id) -> bool:
    c = CARD_TABLE.get(card_id)
    return bool(c is not None and getattr(c, "basic", False)
                and card_type(card_id) == CardType.POKEMON)


def is_ex(card_id) -> bool:
    c = CARD_TABLE.get(card_id)
    return bool(c and (getattr(c, "ex", False) or getattr(c, "megaEx", False)))


def prizes_for(card_id) -> int:
    """Prizes the opponent takes for KO-ing this Pokémon (1 / 2 / 3)."""
    c = CARD_TABLE.get(card_id)
    if c is None:
        return 1
    if getattr(c, "megaEx", False):
        return 3
    if getattr(c, "ex", False):
        return 2
    return 1


def hp_of(card_id) -> int:
    c = CARD_TABLE.get(card_id)
    return getattr(c, "hp", 0) if c is not None else 0


def retreat_cost(card_id) -> int:
    c = CARD_TABLE.get(card_id)
    return getattr(c, "retreatCost", 0) if c is not None else 0


def weakness(card_id) -> str:
    c = CARD_TABLE.get(card_id)
    return energy_name(getattr(c, "weakness", None)) if c is not None else ""


def resistance(card_id) -> str:
    c = CARD_TABLE.get(card_id)
    return energy_name(getattr(c, "resistance", None)) if c is not None else ""


@lru_cache(maxsize=4096)
def attack_ids(card_id) -> tuple:
    c = CARD_TABLE.get(card_id)
    return tuple(getattr(c, "attacks", []) or []) if c is not None else ()


def attack(attack_id):
    return ATTACK_TABLE.get(attack_id)


def attack_damage_base(attack_id) -> int:
    a = ATTACK_TABLE.get(attack_id)
    return getattr(a, "damage", 0) if a is not None else 0


def attack_cost(attack_id) -> int:
    """Number of energy units an attack costs."""
    a = ATTACK_TABLE.get(attack_id)
    return len(getattr(a, "energies", []) or []) if a is not None else 0


@lru_cache(maxsize=4096)
def min_attack_cost(card_id) -> int:
    """Cheapest attack cost for a Pokémon (99 if it has no damaging info)."""
    best = 99
    for aid in attack_ids(card_id):
        best = min(best, attack_cost(aid))
    return best


@lru_cache(maxsize=4096)
def scaling_damage_info(attack_id) -> tuple:
    """``(per_unit, is_bonus, kind)`` for "does N [more] damage for each X" attacks.

    ``is_bonus`` is True when the per-unit damage is *added* to the listed base
    ("does 30 more damage for each ..."), False when the listed damage itself is
    the multiplier form ("does 30 damage for each ..." with base 0/×).
    ``kind`` tags what X counts so the live board can price it:
      energy_both_active | energy_self | counters_self | opp_bench | my_bench |
      opp_hand | heads | prizes_taken | my_board | other  ("" = not scaling).
    """
    a = ATTACK_TABLE.get(attack_id)
    if a is None:
        return (0, False, "")
    text = (getattr(a, "text", "") or "").lower()
    m = re.search(r"(\d+)\s+(more\s+)?damage for each", text)
    if not m:
        return (0, False, "")
    per, bonus = int(m.group(1)), bool(m.group(2))
    rest = text[m.end():m.end() + 90]
    if "energy attached to both active" in rest:
        kind = "energy_both_active"
    elif "energy attached to this" in rest:
        kind = "energy_self"
    elif "damage counter on this" in rest:
        kind = "counters_self"
    elif "opponent" in rest and "bench" in rest:
        kind = "opp_bench"
    elif "your bench" in rest:
        kind = "my_bench"
    elif "opponent" in rest and "hand" in rest:
        kind = "opp_hand"
    elif "opponent" in rest and "ex" in rest and "in play" in rest:
        kind = "opp_ex"   # Tenacious Tail: 60 per opposing Pokémon ex in play
    elif "heads" in rest:
        kind = "heads"
    elif "prize" in rest:
        kind = "prizes_taken"
    elif "in play" in rest or "for each of your" in m.group(0) + rest:
        kind = "my_board"
    else:
        kind = "other"
    return (per, bonus, kind)


@lru_cache(maxsize=4096)
def self_damage(attack_id) -> tuple:
    """``(to_self, to_each_bench)`` — damage this attack deals to OUR side.

    Covers "This Pokémon also does N damage to itself" and "also does N damage
    to each of your Benched Pokémon" (Earthquake). Without this the policy
    happily farms its own bench into prizes for the opponent.
    """
    a = ATTACK_TABLE.get(attack_id)
    if a is None:
        return (0, 0)
    text = (getattr(a, "text", "") or "").lower()
    me = re.search(r"does (\d+) damage to itself", text)
    bench = re.search(r"does (\d+) damage to each of your benched", text)
    return (int(me.group(1)) if me else 0, int(bench.group(1)) if bench else 0)


@lru_cache(maxsize=4096)
def fixed_snipe_damage(attack_id) -> int:
    """Damage of "does N damage to 1 of your opponent's ... Pokémon" attacks
    whose printed damage is 0 (Cruel Arrow-style: the number lives in the text).
    Without this they read as do-nothing attacks and a sniper never fires."""
    a = ATTACK_TABLE.get(attack_id)
    if a is None or getattr(a, "damage", 0):
        return 0
    text = (getattr(a, "text", "") or "").lower()
    m = re.search(r"does (\d+) damage to 1 of your opponent", text)
    return int(m.group(1)) if m else 0


# Static per-unit estimates used when no live board is available. Energy-scaling
# attacks get a generous count (an accelerating deck keeps 4+ energy in play by
# mid-game) so those attackers rate as the deck's ace instead of as 30-damage chip.
_STATIC_UNITS = {"energy_both_active": 4, "energy_self": 3, "heads": 1, "opp_ex": 2}


@lru_cache(maxsize=4096)
def max_attack_damage(card_id) -> int:
    """Largest expected damage across a Pokémon's attacks (rough attacker rating)."""
    best = 0
    for aid in attack_ids(card_id):
        base = attack_damage_base(aid)
        per, bonus, kind = scaling_damage_info(aid)
        est = base
        if per > 0:
            est = (base if bonus else 0) + per * _STATIC_UNITS.get(kind, 2)
        best = max(best, base, est, fixed_snipe_damage(aid))
    return best


def is_attacker(card_id) -> bool:
    """Heuristic: a Pokémon that can deal damage is an attacker."""
    return is_pokemon(card_id) and max_attack_damage(card_id) > 0


def evolves_from_name(card_id):
    c = CARD_TABLE.get(card_id)
    return getattr(c, "evolvesFrom", None) if c is not None else None


def name_of(card_id) -> str:
    c = CARD_TABLE.get(card_id)
    return getattr(c, "name", str(card_id)) if c is not None else str(card_id)


@lru_cache(maxsize=1)
def _name_to_ids():
    table = {}
    for cid, c in CARD_TABLE.items():
        table.setdefault(getattr(c, "name", ""), []).append(cid)
    return table


def ids_by_name(name) -> list:
    return list(_name_to_ids().get(name, []))


def evolves_into_ids(card_id) -> list:
    """Card ids that evolve directly from this card (by name match)."""
    nm = name_of(card_id)
    out = []
    for cid, c in CARD_TABLE.items():
        if getattr(c, "evolvesFrom", None) == nm:
            out.append(cid)
    return out


# ── Text-based trainer role tags (best-effort, never required) ───────────────
# The engine only ever offers legal moves, so misclassifying a trainer at worst
# changes priority, never legality. We read the skill/attack text where present.
def _card_text(card_id) -> str:
    c = CARD_TABLE.get(card_id)
    if c is None:
        return ""
    parts = []
    for s in getattr(c, "skills", []) or []:
        parts.append(getattr(s, "text", "") or "")
        parts.append(getattr(s, "name", "") or "")
    return " ".join(parts).lower()


@lru_cache(maxsize=4096)
def attack_gated_nothing(attack_id) -> bool:
    """True for attacks gated by a condition that can null the whole attack
    (e.g. Iron Boulder's "If ... this attack does nothing"). Its listed damage is
    unreliable, so the heuristic should not chase it."""
    a = ATTACK_TABLE.get(attack_id)
    if a is None:
        return False
    return "does nothing" in (getattr(a, "text", "") or "").lower()


@lru_cache(maxsize=4096)
def attaches_energy_from_discard(card_id) -> bool:
    """True for items like Wondrous Patch / Reboot Pod that accelerate energy
    *out of the discard pile* — these only work once the discard holds energy."""
    t = _card_text(card_id)
    return ("attach" in t and "energy" in t and "discard pile" in t)


@lru_cache(maxsize=4096)
def trainer_roles(card_id) -> frozenset:
    """Tag a trainer/item with coarse roles used by the policy to prioritise."""
    t = _card_text(card_id)
    roles = set()
    if not t:
        return frozenset(roles)
    if "draw" in t:
        roles.add("draw")
    if "search your deck" in t or "look at the top" in t or "from your deck" in t:
        roles.add("search")
    if "basic pokémon" in t or "basic pokemon" in t:
        roles.add("ball")
    if "attach" in t and "energy" in t:
        roles.add("energy_accel")
    if "switch" in t and "opponent" in t:
        roles.add("gust")  # Boss's Orders-style
    if "heal" in t or "remove" in t and "damage" in t:
        roles.add("heal")
    if "discard" in t and "energy" in t and "opponent" in t:
        roles.add("disrupt")
    if "your turn ends" in t:
        roles.add("ends_turn")  # Boxed Order-style: powerful but must be played LAST
    return frozenset(roles)

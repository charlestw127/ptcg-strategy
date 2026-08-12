"""Deck-agnostic scoring policy.

The original agent hardcoded Iono's Bellibolt card ids. This version derives
everything (attackers, evolution lines, energy types, the "ace" attacker) from
the engine card data plus the deck list, so a single policy pilots *any* legal
60-card deck competently. It scores every legal option; the caller picks the
highest and turns it into a legal selection.
"""

from __future__ import annotations

import re
from collections import defaultdict

from . import carddata as cd

try:
    from cg.api import AreaType, CardType, OptionType, SelectContext
    _ENUMS_OK = True
except Exception:  # pragma: no cover
    _ENUMS_OK = False


LOW_DECK_COUNT = 6        # below this, stop firing draw/shuffle effects that deck us out
MAX_COMFORTABLE_HAND = 7  # don't over-draw past this


class DeckProfile:
    """Static analysis of our deck list, computed once and reused every turn."""

    def __init__(self, deck_ids):
        ids = list(deck_ids or [])
        self.counts = defaultdict(int)
        for i in ids:
            self.counts[i] += 1
        self.pokemon = {i for i in self.counts if cd.is_pokemon(i)}
        self.basics = {i for i in self.pokemon if cd.is_basic_pokemon(i)}
        self.attackers = {i for i in self.pokemon if cd.is_attacker(i)}
        self.evolutions = {i for i in self.pokemon
                           if cd.evolves_from_name(i) is not None}
        # Energy types this deck cares about (from its basic energy + the energy
        # its attackers actually need).
        self.energy_ids = {i for i in self.counts if cd.is_basic_energy(i)}
        self.energy_types = {cd.energy_name(cd.card(i).energyType)
                             for i in self.energy_ids if cd.card(i)}
        # The ace: highest-damage attacker we run (used to focus setup/energy).
        self.ace = max(self.attackers, key=cd.max_attack_damage, default=None)
        # Attackers whose damage scales with attached energy (Myriad Leaf Shower
        # et al.): energy keeps paying past the attack's printed cost, so the
        # policy should keep feeding them instead of stopping at min cost.
        self.energy_scaling = set()
        for i in self.attackers:
            for aid in cd.attack_ids(i):
                per, _, kind = cd.scaling_damage_info(aid)
                if per > 0 and kind in ("energy_both_active", "energy_self"):
                    self.energy_scaling.add(i)
        # Does this deck accelerate energy out of the discard (Wondrous Patch /
        # Reboot Pod ...)? If so the policy will deliberately seed the discard
        # with a spare energy so that engine actually comes online.
        self.discard_accel = any(cd.attaches_energy_from_discard(i) for i in self.counts)

    def is_my_attacker(self, card_id) -> bool:
        return card_id in self.attackers or cd.is_attacker(card_id)


def _attacker_energy_type(pokemon):
    c = cd.card(pokemon.id) if pokemon is not None else None
    return cd.energy_name(getattr(c, "energyType", None)) if c is not None else ""


def _count_scaling_units(kind, attack_id, attacker, defender, state, my_index):
    """Count the live-board quantity a scaling attack multiplies its damage by."""
    me = state.players[my_index]
    opp = state.players[1 - my_index]
    if kind == "energy_both_active":
        a = len(getattr(attacker, "energies", []) or [])
        d = len(getattr(defender, "energies", []) or []) if defender is not None else 0
        return a + d
    if kind == "energy_self":
        return len(getattr(attacker, "energies", []) or [])
    if kind == "counters_self":
        return max(0, (getattr(attacker, "maxHp", 0) - getattr(attacker, "hp", 0)) // 10)
    if kind == "opp_bench":
        return sum(1 for p in (opp.bench or []) if p is not None)
    if kind == "my_bench":
        return sum(1 for p in (me.bench or []) if p is not None)
    if kind == "opp_hand":
        return getattr(opp, "handCount", 0)
    if kind == "opp_ex":
        return sum(1 for p in (list(opp.active or []) + list(opp.bench or []))
                   if p is not None and cd.is_ex(p.id))
    if kind == "heads":
        return 1  # expected value of "flip until tails"
    if kind == "prizes_taken":
        return 6 - len(me.prize)
    if kind == "my_board":
        board = [p for p in (list(me.active or []) + list(me.bench or [])) if p is not None]
        # Optional family filter, e.g. "for each of your Team Rocket's Pokémon".
        text = (getattr(cd.attack(attack_id), "text", "") or "").lower()
        fam = None
        fm = re.search(r"for each of your ([a-z'’ ]+?) pok", text)
        if fm:
            fam = fm.group(1).strip()
            if fam in ("", "benched", "remaining"):
                fam = None
        if fam:
            return max(1, sum(1 for p in board if fam in cd.name_of(p.id).lower()))
        return max(1, len(board))
    return 2  # unknown counter: conservative two units


def estimate_damage(attacker_pokemon, attack_id, defender_pokemon,
                    state=None, my_index=None) -> int:
    """Expected damage of attacker's attack into defender.

    Resolves "N [more] damage for each X" scaling off the live board when
    ``state`` is given (static estimate otherwise), then applies weakness and
    resistance to the summed total — the order the real game uses.
    """
    if attacker_pokemon is None:
        return 0
    base = cd.attack_damage_base(attack_id)
    per, bonus, kind = cd.scaling_damage_info(attack_id)
    raw = base
    if per > 0:
        if state is not None and my_index is not None:
            units = _count_scaling_units(kind, attack_id, attacker_pokemon,
                                         defender_pokemon, state, my_index)
        else:
            units = cd._STATIC_UNITS.get(kind, 2)
        raw = (base if bonus else 0) + per * units
    if raw <= 0:
        # Cruel Arrow-style fixed snipes ("does N damage to 1 of your
        # opponent's Pokémon", printed damage 0): real damage, chosen target,
        # no weakness applied — return as-is.
        return cd.fixed_snipe_damage(attack_id)
    # Attacks gated by an all-or-nothing condition (e.g. "this attack does
    # nothing if ...") can't be trusted to deal their listed damage, so the
    # heuristic treats them as a last resort rather than a real hit.
    if cd.attack_gated_nothing(attack_id):
        return 1
    if defender_pokemon is None:
        return raw
    atk_type = _attacker_energy_type(attacker_pokemon)
    if atk_type:
        if cd.weakness(defender_pokemon.id) == atk_type:
            raw *= 2
        elif cd.resistance(defender_pokemon.id) == atk_type:
            raw = max(0, raw - 30)
    return raw


def best_damage(attacker_pokemon, defender_pokemon, state=None, my_index=None) -> int:
    if attacker_pokemon is None:
        return 0
    return max((estimate_damage(attacker_pokemon, aid, defender_pokemon, state, my_index)
                for aid in cd.attack_ids(attacker_pokemon.id)), default=0)


# ── selection-shaping helpers ───────────────────────────────────────────────
def normalize(ranked, scores, select):
    """Score-sorted indices -> a legal selection honouring [minCount, maxCount]."""
    n = len(select.option)
    minc = max(0, min(getattr(select, "minCount", 0), n))
    maxc = max(minc, min(getattr(select, "maxCount", n), n))
    out, seen = [], set()
    for i in ranked:
        if not (0 <= i < n) or i in seen:
            continue
        s = scores[i] if i < len(scores) else 0
        if s > 0 or len(out) < minc:
            out.append(i)
            seen.add(i)
        if len(out) >= maxc:
            break
    for i in range(n):
        if len(out) >= minc:
            break
        if i not in seen:
            out.append(i)
            seen.add(i)
    return out


def legal_fallback(select) -> list:
    try:
        n = len(select.option)
        return list(range(min(max(0, getattr(select, "minCount", 0)), n)))
    except Exception:
        return []


def legal_fallback_from_dict(obs_dict) -> list:
    try:
        sel = obs_dict.get("select") or {}
        opts = sel.get("option") or []
        return list(range(min(max(0, sel.get("minCount", 0)), len(opts))))
    except Exception:
        return []


def _get_card(obs, area, index, player_index):
    """Resolve an option's (area, index, playerIndex) to the Card/Pokemon."""
    try:
        state = obs.current
        player = state.players[player_index] if player_index is not None else None
        if area == AreaType.DECK:
            return _safe(getattr(obs.select, "deck", None), index)
        if area == AreaType.HAND:
            return _safe(getattr(player, "hand", None), index)
        if area == AreaType.DISCARD:
            return _safe(getattr(player, "discard", None), index)
        if area == AreaType.ACTIVE:
            return _safe(getattr(player, "active", None), index)
        if area == AreaType.BENCH:
            return _safe(getattr(player, "bench", None), index)
        if area == AreaType.PRIZE:
            return _safe(getattr(player, "prize", None), index)
        if area == AreaType.STADIUM:
            return _safe(getattr(state, "stadium", None), index)
        if area == AreaType.LOOKING:
            return _safe(getattr(state, "looking", None), index)
        return None
    except Exception:
        return None


def _safe(seq, idx):
    try:
        if seq is None or idx is None or idx < 0 or idx >= len(seq):
            return None
        return seq[idx]
    except Exception:
        return None


class Policy:
    """Score every legal option for the current selection; higher = better."""

    def __init__(self, obs, profile: DeckProfile):
        self.obs = obs
        self.profile = profile
        self.state = obs.current
        self.select = obs.select
        self.context = self.select.context
        self.mi = self.state.yourIndex
        self.oi = 1 - self.mi
        self.me = self.state.players[self.mi]
        self.opp = self.state.players[self.oi]
        self.active = self.me.active[0] if self.me.active else None
        self.opp_active = self.opp.active[0] if self.opp.active else None
        self.stadium_id = self.state.stadium[0].id if self.state.stadium else 0

        self.field = defaultdict(int)
        self.hand = defaultdict(int)
        self.discard = defaultdict(int)
        for p in self._board():
            if p is not None:
                self.field[p.id] += 1
        for c in (self.me.hand or []):
            self.hand[c.id] += 1
        for c in (self.me.discard or []):
            self.discard[c.id] += 1

    # — board accessors —
    def _board(self):
        return list(self.me.active or []) + list(self.me.bench or [])

    def _hand_size(self) -> int:
        return sum(self.hand.values())

    def _open_bench(self) -> bool:
        used = sum(1 for p in (self.me.bench or []) if p is not None)
        return used < getattr(self.me, "benchMax", 5)

    def _attackers_in_play(self) -> int:
        return sum(1 for p in self._board()
                   if p is not None and self.profile.is_my_attacker(p.id))

    def _has_energy_in_hand(self) -> bool:
        return any(cd.is_energy(c.id) for c in (self.me.hand or []))

    def _energy_cap(self, pokemon_id) -> int:
        """How much energy this attacker usefully holds (past cost for scalers)."""
        cap = cd.min_attack_cost(pokemon_id)
        if pokemon_id in self.profile.energy_scaling:
            cap += 3
        return cap

    def _needs_energy(self, pokemon) -> bool:
        if pokemon is None or not self.profile.is_my_attacker(pokemon.id):
            return False
        return len(pokemon.energies) < self._energy_cap(pokemon.id)

    def _any_attacker_needs_energy(self) -> bool:
        return any(self._needs_energy(p) for p in self._board() if p is not None)

    def _energy_in_discard(self) -> int:
        return sum(n for cid, n in self.discard.items() if cd.is_energy(cid))

    def _hand_energy(self) -> int:
        return sum(n for cid, n in self.hand.items() if cd.is_energy(cid))

    def _energy_keep_target(self) -> int:
        """Hand energy worth protecting: one per in-play hand-attach scaler +1.

        Teal Dance-style decks convert hand energy into damage AND draw every
        turn — energy below this count is the deck's fuel, not discard fodder.
        """
        if not self.profile.energy_scaling:
            return 0
        bodies = sum(1 for p in self._board()
                     if p is not None and p.id in self.profile.energy_scaling)
        return bodies + 1

    # — entry point —
    def choose(self) -> list:
        opts = self.select.option
        if not opts or self.select.maxCount == 0:
            return legal_fallback(self.select)
        scores = [self._score(o) for o in opts]
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return normalize(ranked, scores, self.select)

    def scores(self) -> list:
        """Raw per-option scores (used by the search planner)."""
        return [self._score(o) for o in self.select.option]

    def _score(self, o) -> float:
        t = o.type
        if t == OptionType.ATTACK:
            return self._score_attack(o)
        if t == OptionType.ABILITY:
            return self._score_ability(o)
        if t == OptionType.EVOLVE:
            return self._score_evolve(o)
        if t == OptionType.PLAY:
            return self._score_play(o)
        if t in (OptionType.ATTACH, OptionType.ENERGY):
            return self._score_attach(o)
        if t == OptionType.RETREAT:
            return self._score_retreat()
        if t == OptionType.CARD:
            return self._score_card(o)
        if t == OptionType.NUMBER:
            return float(o.number) if o.number is not None else 0.0
        if t == OptionType.YES:
            return self._score_yes()
        if t == OptionType.NO:
            return self._score_no()
        if t == OptionType.SPECIAL_CONDITION:
            return 1.0
        if t == OptionType.END:
            return 0.0
        return 0.0

    # — attack —
    def _score_attack(self, o) -> float:
        if self.active is None or self.opp_active is None:
            return 5.0
        dmg = estimate_damage(self.active, o.attackId, self.opp_active,
                              self.state, self.mi)
        if dmg <= 0:
            # Non-damaging attacks can still be useful (status/disruption); take
            # them over ending the turn but well below a damaging swing.
            return 2.0 if cd.attack_damage_base(o.attackId) == 0 else -1.0
        score = 1000 + min(dmg, 300)
        if self.opp_active.hp <= dmg:
            score += 3000 + cd.prizes_for(self.opp_active.id) * 250
        return score - self._self_damage_cost(o.attackId)

    def _self_damage_cost(self, attack_id) -> float:
        """Price the damage an attack deals to our OWN board.

        Chip damage is a mild penalty; anything that would knock out one of our
        own Pokémon is priced at the prizes it hands the opponent, so the
        policy stops farming its own bench (Earthquake, Dynamic Press).
        """
        to_self, to_bench = cd.self_damage(attack_id)
        if not to_self and not to_bench:
            return 0.0
        cost = 0.0
        if to_self and self.active is not None:
            cost += to_self * 2
            if self.active.hp <= to_self:
                cost += 2500 + cd.prizes_for(self.active.id) * 800
        if to_bench:
            for p in (self.me.bench or []):
                if p is None:
                    continue
                cost += to_bench * 2
                if p.hp <= to_bench:
                    cost += 2500 + cd.prizes_for(p.id) * 800
        return cost

    # — abilities —
    def _score_ability(self, o) -> float:
        card = _get_card(self.obs, o.area, o.index, self.mi)
        if card is None:
            return 0.0
        text = cd._card_text(card.id)
        # Energy-acceleration abilities first — Teal Dance-style abilities also
        # say "draw", and the draw branch's over-draw guard must not refuse them.
        # Self-attach abilities on the ACTIVE run first: its energy is what an
        # energy-scaling attack actually counts.
        if "energy" in text and ("attach" in text or "move" in text):
            if "draw" in text and self.me.deckCount <= 3:
                return -1.0  # the bundled draw is mandatory; don't deck out
            active_bonus = 200 if o.area == AreaType.ACTIVE else 0
            if self._any_attacker_needs_energy():
                return (16000 if "draw" in text else 15000) + active_bonus
            return (6000 if "draw" in text else 1500) + active_bonus
        # Draw abilities: don't deck out / over-draw.
        if "draw" in text:
            if self.me.deckCount <= LOW_DECK_COUNT or self._hand_size() >= MAX_COMFORTABLE_HAND:
                return -1.0
            return 11000
        return 12000  # most abilities are beneficial; engine only offers legal ones

    # — evolve —
    def _score_evolve(self, o) -> float:
        target = _get_card(self.obs, o.inPlayArea, o.inPlayIndex, self.mi)
        if target is None:
            return 0.0
        card = _get_card(self.obs, AreaType.HAND, o.index, self.mi)
        cid = card.id if card is not None else None
        # Prefer evolving into attackers, the ace most of all, and onto a target
        # that already carries energy (don't waste the investment).
        base = 19000.0
        if cid is not None and cd.is_attacker(cid):
            base = 20500.0
            if cid == self.profile.ace:
                base = 21000.0
        return base + len(getattr(target, "energies", []) or []) * 20

    # — play from hand —
    def _score_play(self, o) -> float:
        card = _get_card(self.obs, AreaType.HAND, o.index, self.mi)
        if card is None:
            return 0.0
        if cd.is_pokemon(card.id):
            return self._score_play_pokemon(card)
        return self._score_play_trainer(card)

    def _score_play_pokemon(self, card) -> float:
        cid, n = card.id, self.field.get(card.id, 0)
        if not cd.is_basic_pokemon(cid):
            return 0.0  # evolutions are placed via EVOLVE, not PLAY
        # Basics: fill the board. Slightly favour ones that lead to attackers and
        # avoid stacking many copies of the same basic.
        score = 17000.0 - 200 * n
        if cd.max_attack_damage(cid) > 0:
            score += 800
        if any(cd.is_attacker(e) for e in cd.evolves_into_ids(cid)):
            score += 600  # an evolution-line starter
        if not self._open_bench():
            score -= 16000  # no room; only play if forced
        return score

    def _score_play_trainer(self, card) -> float:
        cid = card.id
        roles = cd.trainer_roles(cid)
        if "ends_turn" in roles:
            # Boxed Order-style: ends our turn on resolution. Worth more than a
            # bare utility attack, but never before real actions or a damaging
            # attack — score it just above the do-nothing floor.
            return 2.5
        thin_hand = self._hand_size() <= 4
        few_attackers = self._attackers_in_play() < 2
        if cd.is_supporter(cid):
            if self.state.supporterPlayed:
                return -1.0
            if "draw" in roles:
                if self.me.deckCount <= LOW_DECK_COUNT:
                    return -1.0
                return 12000 if thin_hand else 2600
            if "gust" in roles:
                # Boss-style: only burn the supporter slot when a dragged-up
                # target actually pays — a KO, or an energy-loaded body (which
                # feeds energy-scaling attacks). Otherwise hold it.
                best = 0.0
                for p in (self.opp.bench or []):
                    if p is None:
                        continue
                    if self.active is not None and \
                            best_damage(self.active, p, self.state, self.mi) >= p.hp:
                        best = max(best, 9500 + cd.prizes_for(p.id) * 250)
                    elif len(p.energies) >= 2:
                        best = max(best, 9200)
                return best if best > 0 else 1200.0
            if "search" in roles or "ball" in roles:
                return 11000 if few_attackers else 1500
            return 9000  # generic supporter
        if cd.is_stadium(cid):
            return self._score_stadium(cid)
        if cd.is_tool(cid):
            return 1500  # tools are situational; attach if nothing better
        # Items
        if "ball" in roles or "search" in roles:
            return 13000 if (self._open_bench() and few_attackers) else 800
        if "energy_accel" in roles:
            return 8000 if self._any_attacker_needs_energy() else 700
        if "draw" in roles:
            return 7000 if (thin_hand and self.me.deckCount > LOW_DECK_COUNT) else 500
        if "heal" in roles:
            hurt = self.active is not None and self.active.hp < getattr(self.active, "maxHp", self.active.hp)
            return 6000 if hurt else 200
        return 4000  # unknown item; mild

    def _score_stadium(self, cid) -> float:
        if self.state.stadiumPlayed or self.stadium_id == cid:
            return -1.0
        if self.stadium_id and self.stadium_id != cid:
            return 9500  # replace the opponent's stadium
        return 5000

    # — attach energy —
    def _score_attach(self, o) -> float:
        target = _get_card(self.obs, o.inPlayArea, o.inPlayIndex, self.mi)
        if target is None:
            return 0.0
        return self._energy_target_score(target, o.inPlayArea == AreaType.ACTIVE)

    def _energy_target_score(self, pokemon, is_active) -> float:
        if not self.profile.is_my_attacker(pokemon.id):
            base = 200.0
        else:
            e = len(pokemon.energies)
            need = cd.min_attack_cost(pokemon.id)
            scaling = pokemon.id in self.profile.energy_scaling
            if e < need:
                base = 8000.0
            elif scaling and e < need + 3:
                base = 4000.0  # each extra unit is real damage — taper, no cliff
            elif scaling:
                base = 2500.0
            else:
                base = 1200.0
            base += min(cd.max_attack_damage(pokemon.id), 300)  # feed bigger hitters first
            if pokemon.id == self.profile.ace:
                base += 400
            if is_active and scaling:
                base += 300  # the active's energy counts for the attack NOW
        if is_active:
            base += 150
        return base

    # — retreat —
    def _score_retreat(self) -> float:
        if self.active is None or self.opp_active is None:
            return -1.0
        active_dmg = best_damage(self.active, self.opp_active, self.state, self.mi)
        # Retreating pays energy off the retreater — for an energy-scaling
        # attacker every unit lost is permanent damage, so price it in.
        cost = cd.retreat_cost(self.active.id)
        loss = cost * (30 if self.active.id in self.profile.energy_scaling else 10)
        best_ready = 0.0
        for p in (self.me.bench or []):
            if p is None or not self.profile.is_my_attacker(p.id):
                continue
            if len(p.energies) >= cd.min_attack_cost(p.id):
                best_ready = max(best_ready, best_damage(p, self.opp_active, self.state, self.mi))
        if best_ready > active_dmg + 40 + loss:
            return 7000.0
        # Survival: the active is about to be KO'd — bank a loaded body rather
        # than gifting the prizes, as long as someone on the bench can fight.
        incoming = best_damage(self.opp_active, self.active, self.state, self.oi)
        if (incoming >= self.active.hp and len(self.active.energies) > cost
                and best_ready > 0):
            return 6500.0
        if active_dmg > 0:
            return -1.0  # active can fight; keep it
        # Active is walled (0 damage): bring up anyone who can break through.
        for p in (self.me.bench or []):
            if p is not None and best_damage(p, self.opp_active, self.state, self.mi) > 0:
                return 6000.0
        return -1.0

    # — CARD sub-contexts —
    def _score_card(self, o) -> float:
        ctx = self.context
        card = _get_card(self.obs, o.area, o.index, o.playerIndex)
        if card is None:
            return 0.0
        if ctx in (SelectContext.SWITCH, SelectContext.TO_ACTIVE):
            return self._score_promote(o, card)
        if ctx == SelectContext.SETUP_ACTIVE_POKEMON:
            return self._score_setup_active(card)
        if ctx in (SelectContext.SETUP_BENCH_POKEMON, SelectContext.TO_BENCH,
                   SelectContext.TO_FIELD):
            return self._score_to_bench(card)
        if ctx in (SelectContext.TO_HAND, SelectContext.LOOK):
            return self._score_want_card(card)
        if ctx == SelectContext.ATTACH_TO:
            return self._energy_target_score(card, o.inPlayArea == AreaType.ACTIVE) \
                if hasattr(card, "energies") else 0.0
        if ctx in (SelectContext.ATTACH_FROM, SelectContext.TO_HAND_ENERGY):
            return 100.0 if cd.is_energy(card.id) else 10.0
        if ctx in (SelectContext.DISCARD, SelectContext.DISCARD_CARD_OR_ATTACHED_CARD,
                   SelectContext.DISCARD_ENERGY, SelectContext.DISCARD_ENERGY_CARD):
            return self._score_discard(card)
        if ctx in (SelectContext.DAMAGE_COUNTER, SelectContext.DAMAGE_COUNTER_ANY,
                   SelectContext.DAMAGE):
            if hasattr(card, "hp") and o.playerIndex == self.oi:
                # Prefer targets we can actually finish (low remaining HP),
                # then prize value — a KO now beats chip on a full-HP ex.
                return 10000 - getattr(card, "hp", 0) * 5 + cd.prizes_for(card.id) * 300
            return -1.0
        if ctx in (SelectContext.HEAL, SelectContext.REMOVE_DAMAGE_COUNTER):
            if o.playerIndex == self.mi and hasattr(card, "hp"):
                return (getattr(card, "maxHp", 0) - getattr(card, "hp", 0)) + 1
            return 0.0
        if ctx in (SelectContext.TO_DECK, SelectContext.TO_DECK_BOTTOM,
                   SelectContext.TO_PRIZE, SelectContext.TO_DECK_ENERGY):
            return self._score_putback(card)
        return 1.0

    def _score_promote(self, o, card) -> float:
        if not hasattr(card, "energies"):
            return 0.0
        if o.playerIndex == self.oi:
            # Gust target (Boss's Orders / Prime Catcher): drag up whatever we
            # can KO — and otherwise the most energy-loaded, frailest body
            # (defender energy literally adds damage to energy-scaling attacks).
            score = 100.0 + 30.0 * len(card.energies) - 0.1 * getattr(card, "hp", 0)
            if self.active is not None and \
                    best_damage(self.active, card, self.state, self.mi) >= getattr(card, "hp", 10 ** 9):
                score += 2000 + cd.prizes_for(card.id) * 250
            return score
        if o.playerIndex != self.mi:
            return 0.0
        score = len(card.energies) * 10.0
        if self.opp_active is not None and best_damage(card, self.opp_active, self.state, self.mi) > 0:
            score += 200
        score += min(cd.max_attack_damage(card.id), 300) * 0.5
        if card.id == self.profile.ace:
            score += 120
        return score + 1

    def _score_setup_active(self, card) -> float:
        # Lead with our biggest attacker, not a low-impact utility basic (e.g. a
        # find-item Patrat). Weighting by damage keeps the real threat in the
        # Active Spot so the energy we attach actually gets to swing.
        s = 1.0 + min(cd.max_attack_damage(card.id), 300) * 0.05
        if any(cd.is_attacker(e) for e in cd.evolves_into_ids(card.id)):
            s += 3
        if card.id == self.profile.ace:
            s += 5
        return s

    def _score_to_bench(self, card) -> float:
        if not cd.is_pokemon(card.id):
            return 0.0
        n = self.field.get(card.id, 0)
        s = 100.0 - 30 * n
        if any(cd.is_attacker(e) for e in cd.evolves_into_ids(card.id)):
            s += 100
        if cd.max_attack_damage(card.id) > 0:
            s += 50
        return s

    def _score_want_card(self, card) -> float:
        """How much we want to pull this card from deck/look into hand."""
        cid = card.id
        score = 200.0 - self.hand.get(cid, 0) * 60
        in_play_line = self.field.get(cid, 0)
        if cd.is_attacker(cid):
            score += 80 - in_play_line * 30
        elif cd.is_pokemon(cid):
            # evolution piece: want it if its pre-evo is around
            evo_from = cd.evolves_from_name(cid)
            if evo_from and any(cd.name_of(p.id) == evo_from for p in self._board() if p):
                score += 70
            elif cd.is_basic_pokemon(cid):
                score += 30
        elif cd.is_energy(cid):
            keep = self._energy_keep_target()
            if keep:
                # Hand-attach scaler decks: keep the engine fed — a fetched
                # energy is +damage and +draw the same turn, not a dead dupe.
                return 190.0 if self._hand_energy() < keep else 60.0
            score += 35 if self._any_attacker_needs_energy() else 10
        elif cd.is_supporter(cid) and "draw" in cd.trainer_roles(cid):
            score += 40
        return score

    def _score_discard(self, card) -> float:
        cid = card.id
        if cd.is_energy(cid):
            # Decks that re-attach energy from the discard (Wondrous Patch /
            # Reboot Pod) want a little energy sitting in the discard. If none is
            # there yet and we hold a spare, pitch one to switch that engine on.
            if (self.profile.discard_accel and self._energy_in_discard() == 0
                    and self.hand.get(cid, 0) >= 2):
                return 40.0
            keep = self._energy_keep_target()
            if keep and not self.profile.discard_accel:
                # Hand energy is this deck's per-turn fuel; only surplus beyond
                # a full round of ability attachments is discardable.
                return 20.0 if self._hand_energy() > keep else -80.0
            return 20.0 if self.hand.get(cid, 0) >= 3 else -60.0
        if self.hand.get(cid, 0) >= 2:
            return 60.0
        if cd.is_pokemon(cid) and self.field.get(cid, 0) == 0:
            return -50.0  # don't pitch our only copy of a line piece
        if cd.is_supporter(cid) and self.state.supporterPlayed:
            return 30.0
        return 0.0

    def _score_putback(self, card) -> float:
        cid = card.id
        if cd.is_energy(cid):
            keep = self._energy_keep_target()
            if keep:
                return 40.0 if self._hand_energy() > keep else -40.0
            return 40.0 if self.hand.get(cid, 0) >= 3 else 10.0
        if self.hand.get(cid, 0) >= 2:
            return 60.0
        if cd.is_pokemon(cid):
            return -40.0
        return 10.0

    # — YES / NO —
    def _bad_opening_hand(self) -> bool:
        """Redraw-worthy: no Basic Pokémon, or no way to do anything turn 1."""
        try:
            ids = [c.id for c in (self.me.hand or [])]
            if not any(cd.is_basic_pokemon(i) for i in ids):
                return True
            has_fuel = any(cd.is_energy(i) for i in ids)
            has_gas = any(cd.trainer_roles(i) & {"draw", "search", "ball"} for i in ids)
            return not has_fuel and not has_gas
        except Exception:
            return False

    def _score_yes(self) -> float:
        ctx = self.context
        if ctx == SelectContext.IS_FIRST:
            return 100.0
        if ctx == SelectContext.MULLIGAN:
            return 50.0 if self._bad_opening_hand() else -1.0
        if ctx == SelectContext.COIN_HEAD:
            return 1.0
        return 10.0

    def _score_no(self) -> float:
        if self.context == SelectContext.MULLIGAN:
            return -1.0 if self._bad_opening_hand() else 10.0
        return 0.0

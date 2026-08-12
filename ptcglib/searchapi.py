"""Forward-search planning on top of the engine's search API.

The engine hands every observation a ``search_begin_input`` token and exposes
``search_begin`` / ``search_step`` / ``search_end``. That lets us *simulate*
taking an action and rolling our turn forward, then score the resulting board.

Two strengths are built on this:

* ``lethal_or_best_attack`` — cheap one-step check used by the rules agent: does
  any attack KO the defender / win the game right now?
* ``plan_main_selection`` — per-call lookahead used by the search agent: for each
  candidate action at a MAIN decision, simulate it, greedily play the rest of our
  turn, and keep the action whose end-of-turn board evaluates best.

Everything is wrapped so any failure falls back to the pure policy: a search
hiccup must never produce an illegal move (an illegal move loses instantly).
"""

from __future__ import annotations

import time
from collections import Counter

from . import carddata as cd
from .policy import Policy, best_damage, normalize, legal_fallback

try:
    from cg.api import OptionType, search_begin, search_step, search_end
    _SEARCH_OK = True
except Exception:  # pragma: no cover
    _SEARCH_OK = False


# A valid filler card id for predicting hidden cards (a basic energy always
# exists in the pool and is a legal card id). Used for the opponent's hidden
# zones, whose contents we never play out (rollouts stop at our turn's END).
_FILLER = 4  # Basic Lightning Energy


def _our_filler(profile) -> int:
    """A plausible pad card for OUR hidden zones: the deck's main basic energy."""
    ids = getattr(profile, "energy_ids", None) or ()
    return max(ids, key=lambda i: profile.counts.get(i, 0), default=_FILLER)


def _unseen_ours(obs, profile):
    """Our actual unseen cards: the 60-card list minus everything visible.

    What remains is exactly the deck + face-down prizes (in unknown order). Using
    the real composition instead of filler energy makes simulated deck searches
    and draws find the cards they'd really find — the rollout can e.g. fetch a
    Basic {G} Energy with Energy Search and Teal Dance it on, like the real turn.
    """
    state = obs.current
    me = state.players[state.yourIndex]
    pool = Counter(profile.counts)

    def take(cid):
        if pool.get(cid, 0) > 0:
            pool[cid] -= 1

    for c in (me.hand or []):
        take(c.id)
    for c in (me.discard or []):
        take(c.id)
    for p in list(me.active or []) + list(me.bench or []):
        if p is None:
            continue
        take(p.id)
        for group in ("energyCards", "tools", "preEvolution"):
            for c in (getattr(p, group, []) or []):
                take(c.id)
    for c in (state.stadium or []):
        if getattr(c, "playerIndex", None) == state.yourIndex:
            take(c.id)
    return [cid for cid, n in pool.items() for _ in range(n)]


def _predict_inputs(obs, profile):
    """Build the (deck/prize/hand/active) predictions search_begin requires."""
    state = obs.current
    mi = state.yourIndex
    me = state.players[mi]
    opp = state.players[1 - mi]

    pad = _our_filler(profile)
    unseen = _unseen_ours(obs, profile)
    need = me.deckCount + len(me.prize)
    if len(unseen) < need:  # bookkeeping miss (unknown zone): pad, never crash
        unseen += [pad] * (need - len(unseen))

    # Our deck: if the engine already exposes deck cards it ignores our guess.
    your_deck = [] if getattr(obs.select, "deck", None) is not None \
        else unseen[:me.deckCount]
    your_prize = unseen[me.deckCount:me.deckCount + len(me.prize)] or \
        [pad] * len(me.prize)

    opp_deck = [_FILLER] * opp.deckCount
    opp_prize = [_FILLER] * len(opp.prize)
    opp_hand = [_FILLER] * opp.handCount

    opp_active = []
    if opp.active and opp.active[0] is None:
        # Face-down active we must name; any basic Pokémon id works as a guess.
        opp_active = [_first_basic_pokemon_id()]
    return your_deck, your_prize, opp_deck, opp_prize, opp_hand, opp_active


def _first_basic_pokemon_id():
    for cid, c in cd.CARD_TABLE.items():
        if getattr(c, "basic", False) and cd.card_type(cid) == cd.CardType.POKEMON:
            return cid
    return 37  # last-ditch literal fallback


def _begin(obs, profile):
    yd, yp, od, op, oh, oa = _predict_inputs(obs, profile)
    return search_begin(obs, yd, yp, od, op, oh, oa)


def evaluate(state, mi, profile) -> float:
    """Heuristic value of a state from player ``mi``'s perspective. Higher better."""
    if state.result != -1:
        return 1e9 if state.result == mi else -1e9
    me = state.players[mi]
    opp = state.players[1 - mi]
    s = 0.0
    # Prizes we have taken (our prize pile shrinks as we take prizes).
    s += (6 - len(me.prize)) * 6000
    s -= (6 - len(opp.prize)) * 6000
    # Pressure on the opponent's board.
    opp_bodies = [p for p in list(opp.active or []) + list(opp.bench or []) if p]
    for p in opp_bodies:
        s += (getattr(p, "maxHp", 0) - getattr(p, "hp", 0)) * 2
    s -= len(opp_bodies) * 80
    # Quality of our own board: healthy, energised attackers are good. Energy-
    # scaling attackers keep gaining value past their printed attack cost
    # (tapered, not capped — every extra unit is real damage forever).
    for p in list(me.active or []) + list(me.bench or []):
        if not p:
            continue
        s += getattr(p, "hp", 0) * 0.5
        if profile.is_my_attacker(p.id):
            need = cd.min_attack_cost(p.id)
            e = len(p.energies)
            scaling = p.id in getattr(profile, "energy_scaling", ())
            s += min(e, need) * 350
            if scaling and e > need:
                s += min(e - need, 6) * 150
            s += min(cd.max_attack_damage(p.id), 300) * 0.5
    # Next-swing pressure: energy stacked on the active must show up as damage,
    # or lookahead lines that waste the attachment tie with ones that don't.
    my_active = me.active[0] if me.active else None
    opp_active = opp.active[0] if opp.active else None
    if my_active is not None and opp_active is not None:
        d = best_damage(my_active, opp_active, state, mi)
        s += min(d, 400) * 0.6
        if opp_active.hp <= d:
            s += 300 + cd.prizes_for(opp_active.id) * 150
    s += getattr(me, "handCount", 0) * 6
    return s


def _selected_option_types(sel, picks):
    return [sel.option[i].type for i in picks if 0 <= i < len(sel.option)]


def _greedy_rollout(ss, mi, profile, deadline, step_budget):
    """From SearchState ``ss`` play our turn greedily until END / battle over.

    Returns the evaluation of the reached state. Consumes from ``step_budget``
    (a one-element list acting as a mutable counter)."""
    state = ss.observation.current
    sel = ss.observation.select
    depth = 0
    while sel is not None and state is not None and state.result == -1 and depth < 60:
        if getattr(state, "yourIndex", mi) != mi:
            break  # turn boundary crossed — never act for the simulated opponent
        if step_budget[0] <= 0 or time.time() > deadline:
            break
        try:
            picks = Policy(ss.observation, profile).choose()
        except Exception:
            picks = legal_fallback(sel)
        # Stop at the turn boundary: once we choose END, evaluate the board we built.
        if any(t == OptionType.END for t in _selected_option_types(sel, picks)):
            break
        step_budget[0] -= 1
        ss = search_step(ss.searchId, picks)
        state = ss.observation.current
        sel = ss.observation.select
        depth += 1
    return evaluate(state, mi, profile) if state is not None else -1e9


def plan_main_selection(obs, profile, *, top_k=6, step_budget=400,
                        time_budget=2.5, margin=200.0):
    """Per-call lookahead for a MAIN decision. Returns a selection list or None.

    Considers the policy's top-K candidate actions, simulates each followed by a
    greedy completion of our turn, and returns the action with the best
    end-of-turn evaluation. Returns None to signal "fall back to the policy".

    Crucially, the policy's own #1 pick is the *baseline*: we only deviate from it
    when another line evaluates better by at least ``margin``. The policy is
    already strong, so this guard keeps the search agent >= the rules agent
    instead of being dragged around by evaluation noise.
    """
    if not _SEARCH_OK:
        return None
    sel = obs.select
    n = len(sel.option)
    if n <= 1:
        return None
    mi = obs.current.yourIndex
    deadline = time.time() + time_budget

    try:
        base = Policy(obs, profile)
        scores = base.scores()
    except Exception:
        return None

    # Only the most promising candidates are worth simulating. order[0] is the
    # policy's top pick — our baseline.
    order = sorted(range(n), key=lambda i: scores[i], reverse=True)[:max(2, top_k)]
    policy_pick = order[0]
    # Always keep END as a candidate so "do nothing more" can win on its merits.
    for i in range(n):
        if sel.option[i].type == OptionType.END and i not in order:
            order.append(i)

    budget = [step_budget]
    vals = {}
    for i in order:
        if time.time() > deadline or budget[0] <= 0:
            break
        try:
            ss = _begin(obs, profile)
            ss = search_step(ss.searchId, [i])
            budget[0] -= 1
            vals[i] = _greedy_rollout(ss, mi, profile, deadline, budget)
        except Exception:
            vals[i] = None
        finally:
            try:
                search_end()
            except Exception:
                pass

    scored = {i: v for i, v in vals.items() if v is not None}
    if not scored:
        return None
    best_idx = max(scored, key=scored.get)
    # Only override the policy's pick if the gain clears the margin.
    base_val = scored.get(policy_pick)
    if base_val is None or scored[best_idx] <= base_val + margin:
        best_idx = policy_pick
    return normalize([best_idx], scores, sel)


def lethal_or_best_attack(obs, profile):
    """Cheap check used by the rules agent.

    If an attack is available, simulate each attack option and return the one
    that takes the most prizes / wins (preferring a KO). Returns a selection list
    or None if no attack is worth forcing (let the policy decide setup instead).
    """
    if not _SEARCH_OK:
        return None
    sel = obs.select
    attack_idxs = [i for i, o in enumerate(sel.option) if o.type == OptionType.ATTACK]
    if not attack_idxs:
        return None
    mi = obs.current.yourIndex
    deadline = time.time() + 1.5
    budget = [60]
    # Baseline: the board as it stands. We only force an attack if it actually
    # beats doing nothing — so a whiff (e.g. a gated "does nothing" attack that
    # deals 0) hands control back to the policy to build the board instead.
    try:
        baseline = evaluate(obs.current, mi, profile)
    except Exception:
        baseline = -1e18
    best_idx, best_val = None, -1e18
    for i in attack_idxs:
        if time.time() > deadline:
            break
        try:
            ss = _begin(obs, profile)
            ss = search_step(ss.searchId, [i])
            budget[0] -= 1
            # Evaluate immediately after the attack resolves (KO shows up as a
            # prize taken / battle result), no further rollout needed.
            val = evaluate(ss.observation.current, mi, profile) \
                if ss.observation.current is not None else -1e9
        except Exception:
            val = None
        finally:
            try:
                search_end()
            except Exception:
                pass
        if val is not None and val > best_val:
            best_val, best_idx = val, i
    # No attack improves on the current board -> set up instead of whiffing.
    if best_idx is None or best_val <= baseline + 1.0:
        return None
    try:
        scores = Policy(obs, profile).scores()
    except Exception:
        scores = [0.0] * len(sel.option)
    return normalize([best_idx], scores, sel)

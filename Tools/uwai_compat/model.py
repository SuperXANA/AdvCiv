"""Offline XML model for the five December 10 UWAI decisions.

Read every record in load order, then blend the complete roster, then evaluate.
Values are in authoring units (points, attitude indices and percentages).
evaluate() reports the formulas before DLL fixed-point rounding. fixed_utilities()
reports the corresponding C++ scaled values, in units of 1/2048.
"""

import re
from collections import namedtuple

TRIBUTE = "UWAIPreWarTributeMaxAttitude"
VENGEANCE = "iUWAINemesisVengefulness"
CONCERN = "iUWAIAllyLossConcernPercent"
PARTNER_COST = "iUWAIAngeredPartnerCostPercent"
PRIDE = "iUWAIWarPridePercent"
CANONICAL = (TRIBUTE, VENGEANCE, CONCERN, PARTNER_COST, PRIDE)

OLD_TRIBUTE = "UWAIDemandWarReparationsAttitudeThreshold"
GRUDGE = "UWAIVengefulNemesisAttitudeThreshold"
RESTRAINT = "iUWAIBaseVengefulNemesisWeight"
ALLY = "UWAIProtectiveAllyAttitudeThreshold"
RESPECT = "iUWAIPeaceDefenderRespect"
OLD_PARTNER_COST = "iUWAIDiplomacyTradeValuedPartnerWeight"
OLD_PRIDE = "iUWAIWarPrideWeight"
ALIASES = {
    OLD_TRIBUTE: TRIBUTE, GRUDGE: VENGEANCE, RESTRAINT: VENGEANCE,
    ALLY: CONCERN, RESPECT: CONCERN, OLD_PARTNER_COST: PARTNER_COST,
    OLD_PRIDE: PRIDE,
}
FIELDS = frozenset(CANONICAL) | frozenset(ALIASES)

ATTITUDES = {
    "NONE": -1, "ATTITUDE_FURIOUS": 0, "ATTITUDE_ANNOYED": 1,
    "ATTITUDE_CAUTIOUS": 2, "ATTITUDE_PLEASED": 3, "ATTITUDE_FRIENDLY": 4,
}
DEMAND = "DemandTributeAttitudeThreshold"
REFUSE = "iRefuseToTalkWarThreshold"
PEACE_WEIGHT = "iBasePeaceWeight"
PACT = "DefensivePactRefuseAttitudeThreshold"
WARMONGER = "iWarmongerRespect"
TECH_RAND = "CONTACT_TRADE_TECH"
MAKE_PEACE = "iMakePeaceRand"
STOCK_DEFAULTS = {
    DEMAND: -1, REFUSE: 0, PEACE_WEIGHT: 0, PACT: -1,
    WARMONGER: 0, TECH_RAND: 0, MAKE_PEACE: 0,
}
INT_MAX = 2**31 - 1
INT_MIN = -(2**31)
SCALE = 2048
ATTITUDE_FIELDS = frozenset((TRIBUTE, OLD_TRIBUTE, GRUDGE, ALLY, DEMAND, PACT))
BOUNDS = {
    VENGEANCE: (0, 12), CONCERN: (0, 200), PARTNER_COST: (0, 200),
    PRIDE: (0, 100), RESTRAINT: (-100, 100), RESPECT: (-100, 100),
    OLD_PARTNER_COST: (0, INT_MAX), OLD_PRIDE: (0, 1000),
}

# Store the latent paired draft operands even when masked by a direct override.
# A descendant can explicitly replace the other operand and revive the pair.
State = namedtuple("State", "overrides stock contact_allocated")


def _integer(name, value, low, high):
    if type(value) is int:
        number = value
    else:
        token = str(value).strip()
        if not re.fullmatch(r"[+-]?[0-9]+", token):
            raise ValueError("%s requires a decimal integer, got %r" % (name, value))
        number = int(token)
    if not low <= number <= high:
        raise ValueError("%s requires %d through %d, got %d" % (name, low, high, number))
    return number


def _attitude(name, text):
    if type(text) is int and text in ATTITUDES.values():
        return text
    token = str(text).strip()
    if token not in ATTITUDES:
        raise ValueError("%s has unknown attitude %r" % (name, text))
    return ATTITUDES[token]


def validate_field(name, text):
    """Validate an author-supplied canonical/draft scalar. Invalid input is fatal."""
    if name not in FIELDS:
        raise ValueError("unknown UWAI field %s" % name)
    if name in ATTITUDE_FIELDS:
        return _attitude(name, text)
    return _integer(name, text, *BOUNDS[name])


def read_state(local_fields, local_stock, parent=None, has_nonzero_contact=False):
    """Copy raw parent/default state and apply *local* children, including zeros.

    The caller supplies the appropriate earlier parent/default and extracts
    CONTACT_TRADE_TECH from ContactRands. Set has_nonzero_contact when any local
    ContactRand pair is nonzero: the XML reader retains that array in descendants.
    """
    stock = dict(STOCK_DEFAULTS if parent is None else parent.stock)
    overrides = dict({} if parent is None else parent.overrides)
    for name, value in local_stock.items():
        if name not in STOCK_DEFAULTS:
            raise ValueError("unknown stock dependency %s" % name)
        if name in ATTITUDE_FIELDS:
            stock[name] = _attitude(name, value)
        else:
            stock[name] = _integer(name, value, INT_MIN, INT_MAX)
    values = {name: validate_field(name, value) for name, value in local_fields.items()}

    # Both spellings write the same attitude slot; direct wins in this record.
    if TRIBUTE in values or OLD_TRIBUTE in values:
        overrides[TRIBUTE] = values[TRIBUTE] if TRIBUTE in values else values[OLD_TRIBUTE]

    for direct, pair in ((VENGEANCE, (GRUDGE, RESTRAINT)), (CONCERN, (ALLY, RESPECT))):
        supplied = [name for name in pair if name in values]
        for name in supplied:
            overrides[name] = values[name]
        if direct in values:
            overrides[direct] = values[direct]
        elif supplied:
            overrides.pop(direct, None)

    for direct, draft in ((PARTNER_COST, OLD_PARTNER_COST), (PRIDE, OLD_PRIDE)):
        if direct in values:
            overrides[direct] = values[direct]
        elif draft in values:
            overrides[draft] = values[draft]
            overrides.pop(direct, None)

    allocated = bool(has_nonzero_contact or stock[TECH_RAND] or
                     (parent is not None and parent.contact_allocated))
    return State(overrides, stock, allocated)


def _round_ratio(numerator, denominator):
    # ScaledNum::round uses nearest integer, with exact ties away from zero.
    absolute = (2 * abs(numerator) + denominator) // (2 * denominator)
    return -absolute if numerator < 0 else absolute


def _check_scaled(ticks, name):
    if not INT_MIN <= ticks <= INT_MAX:
        raise ValueError("%s exceeds UWAI fixed-point range during personality blending" % name)


def blend(states, percent=100, excluded=()):
    """Return a new state mapping, after blending the seven stock columns.

    The caller excludes the defaults prototype and any identities/variants
    referenced by LEADER_BARBARIAN. Every other registered personality counts
    once, including unreferenced records. Selection weights play no role.
    The offline model supports interpolation (0..100%).
    """
    percent = _integer("blend percent", percent, 0, 100)
    if percent == 100:
        return dict(states)
    excluded = set(excluded)
    active = [key for key in states if key not in excluded]
    if not active:
        return dict(states)
    result = {key: State(state.overrides, dict(state.stock), state.contact_allocated)
              for key, state in states.items()}
    for name in STOCK_DEFAULTS:
        column = sorted(states[key].stock[name] for key in active)
        _check_scaled(column[0] * SCALE, name)
        _check_scaled(column[-1] * SCALE, name)
        middle = len(column) // 2
        twice_median = column[middle] + column[(len(column) - 1) // 2]
        if len(column) % 2 == 0:
            _check_scaled(twice_median * SCALE, name)  # stats::median adds before division.
        median_term = twice_median * (100 - percent)
        _check_scaled(median_term * (SCALE // 2), name)
        for key in active:
            state = result[key]
            if name == TECH_RAND and not state.contact_allocated:
                # The DLL blends a scratch location. The getter still returns 0.
                continue
            individual_term = state.stock[name] * percent
            _check_scaled(individual_term * SCALE, name)
            weighted = median_term + 2 * individual_term
            _check_scaled(weighted * (SCALE // 2), name)
            state.stock[name] = _round_ratio(weighted, 200)
    return result


def _partner_cost_percent(raw):
    if raw <= 0 or raw >= 16:
        return 25
    if raw == 1:
        return 175
    if raw <= 3:
        return 150
    if raw <= 7:
        return 100
    return 50


def pride_component(state):
    """Return the team aggregation representation as well as the individual unit."""
    values = state.overrides
    if PRIDE in values:
        return "direct", values[PRIDE]
    return "raw", values.get(OLD_PRIDE, state.stock[MAKE_PEACE])


def _pride_percent(raw):
    return max(0.0, min(100.0, max(0, min(120, raw)) * 100 / 110 - 9))


def evaluate(state):
    """Describe one AI's decisions in XML units, retaining stock-only behavior."""
    values, stock = state.overrides, state.stock
    difference = values.get(GRUDGE, stock[REFUSE]) - values.get(RESTRAINT, stock[PEACE_WEIGHT])
    # The paired draft has a smaller safety bound to protect the Loathing term.
    max_grudge = 10485 if GRUDGE in values or RESTRAINT in values else INT_MAX
    vengeance = max(0, min(max_grudge, difference))

    pact = values.get(ALLY, stock[PACT])
    respect = values.get(RESPECT, stock[WARMONGER])
    concern = 90 + 20 * (4 - pact) - 10 * respect**2
    if ALLY in values or RESPECT in values:
        concern = max(0, concern)
    mode, pride = pride_component(state)
    return {
        TRIBUTE: values.get(TRIBUTE, stock[DEMAND]),
        VENGEANCE: values.get(VENGEANCE, vengeance),
        CONCERN: values.get(CONCERN, concern),
        PARTNER_COST: values.get(PARTNER_COST, _partner_cost_percent(
            values.get(OLD_PARTNER_COST, stock[TECH_RAND]))),
        PRIDE: pride if mode == "direct" else _pride_percent(pride),
    }


def fixed_utilities(state):
    """Return exact personal utility multipliers in units of 1/2048.

    The DLL rounds each scaled numerator/denominator conversion separately.
    In particular, an inherited concern and an equal nominal direct percent
    can differ by one tick. Report overflow rather than predicting native
    behavior for extreme stock-only inputs outside the evaluator's domain.
    """
    values, stock = state.overrides, state.stock
    if CONCERN in values:
        concern = _round_ratio(SCALE * values[CONCERN], 100)
    else:
        pact = values.get(ALLY, stock[PACT])
        respect = values.get(RESPECT, stock[WARMONGER])
        has_draft = ALLY in values or RESPECT in values
        if has_draft and abs(respect) > 4:
            concern = 0
        else:
            adjustment = 2 * (4 - pact) - respect**2
            concern = _round_ratio(SCALE * 9, 10) + _round_ratio(SCALE * adjustment, 10)
            if not INT_MIN <= concern <= INT_MAX or respect**2 > INT_MAX:
                raise ValueError("stock Assistance arithmetic exceeds the DLL's signed range")
            if has_draft:
                concern = max(0, concern)
    raw_trade = values.get(OLD_PARTNER_COST, stock[TECH_RAND])
    cost = values.get(PARTNER_COST, _partner_cost_percent(raw_trade))
    mode, pride = pride_component(state)
    if mode == "direct":
        pride_ticks = _round_ratio(SCALE * pride, 100)
    else:
        raw = max(0, min(120, pride))
        pride_ticks = _round_ratio(SCALE * raw, 110) - _round_ratio(SCALE * 9, 100)
        pride_ticks = max(0, min(SCALE, pride_ticks))
    return {CONCERN: concern, PARTNER_COST: _round_ratio(SCALE * cost, 100),
            PRIDE: pride_ticks}


def team_pride_percent(members, leader_index=0):
    """Illustrate AI team aggregation over the supplied living member profiles."""
    if not members:
        return 0.0
    direct_sum = 0
    raw = []
    for member in members:
        mode, value = pride_component(member)
        if mode == "direct":
            direct_sum += value
        else:
            raw.append(value)
    if not raw:
        return direct_sum / len(members)
    total = sum(raw)
    mean = (abs(total) // len(raw)) * (-1 if total < 0 else 1)
    if mean < 0 and len(raw) == len(members):
        return evaluate(members[leader_index])[PRIDE]
    return (direct_sum + len(raw) * _pride_percent(mean)) / len(members)

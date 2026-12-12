"""UWAI roster centers and per-profile effects, independent of XML staging."""

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from math import gcd

from . import matrix, model
from .extra_fields import EXTRA_GROUPS
from .roster import LEADER, LEADER_DEFAULT, Roster, child_map, controls, records
from .xmlio import parse


BLENDS = (0, 25, 50, 75, 100)
POLICIES = {
    "registered": "One vote per eligible registered profile, including unused templates.",
    "leader": "One vote per leader, split equally among its distinct selectable profiles.",
    "probability": "One vote per leader, split by ordinary first-draw weights among eligible choices.",
    "fixed": "Keep the reference roster's registered medians and apply them to every profile.",
    "pooled": "Pool raw XML weights globally. Leaders with larger totals count more.",
}
BARBARIAN = "LEADER_BARBARIAN"
WONDERS = tuple(group[0] for group in EXTRA_GROUPS[:5])
CONFIDENCE = {
    "iUWAITotalWarBaseConfidencePercent": "iMaxWarNearbyPowerRatio",
    "iUWAINavalAttackConfidenceCapBasePercent": "iMaxWarDistantPowerRatio",
    "iUWAILimitedWarBaseConfidencePercent": "iLimitedWarPowerRatio",
}
LOSS = "iUWAIMilitaryLossProductionPercent"
TICKS = (model.CONCERN, model.PARTNER_COST, model.PRIDE)
STOCK = matrix.COLUMNS
OBSERVED = STOCK + WONDERS
DERIVED = (model.CANONICAL + tuple(name + ".ticks" for name in TICKS)
           + ("TeamPrideInput",) + tuple(CONFIDENCE) + (LOSS,))
FIELDS = OBSERVED + DERIVED
ARRAY_POS = {group + "." + key: (group, i)
             for group, keys in matrix.KEYS.items() for i, key in enumerate(keys)}


def selection_masses(roster):
    """Use ordinary, independent initial draws. Shared Type contributions add."""
    masses = {name: Counter() for name in POLICIES if name != "fixed"}
    masses["registered"].update(p for p in roster.nodes if p not in roster.excluded)
    for leader, choices in roster.choices.items():
        if leader in (BARBARIAN, LEADER_DEFAULT):
            continue
        weights = Counter()
        for profile, weight in choices:
            if profile not in roster.excluded:
                weights[profile] += weight
        total = sum(weights.values())
        if not total:
            continue
        if len(weights) > 1 and total > 65535:
            raise ValueError("%s exceeds the normal multi-choice RNG range" % leader)
        for profile, weight in weights.items():
            masses["leader"][profile] += Fraction(1, len(weights))
            masses["probability"][profile] += Fraction(weight, total)
            masses["pooled"][profile] += weight
    for name, mass in masses.items():
        if not mass:
            raise ValueError("no eligible observations under " + name)
    return masses


def integer_masses(mass):
    # Convert arbitrary exact rational votes only once per roster. Never
    # replicate a row thousands of times or compare floating-point sums.
    scale = 1
    for weight in mass.values():
        denominator = weight.denominator
        scale = scale // gcd(scale, denominator) * denominator
    return {p: int(value * scale) for p, value in mass.items()}


def twice_median(samples):
    """Cumulative half, interpolating only across an exact 50:50 gap."""
    counts = Counter()
    for value, mass in samples:
        if mass < 0:
            raise ValueError("negative median mass")
        if mass:
            counts[value] += mass
    balance = sum(counts.values())
    support = sorted(counts)
    for i, value in enumerate(support):
        balance -= 2 * counts[value]
        if balance < 0:
            return 2 * value
        if balance == 0:
            return value + support[i + 1]
    raise ValueError("median needs positive mass")


def sensitivity(pop):
    """How many new rows strictly on one side can move each raw median?

    Reaching exactly half on that side suffices. If the middle is already
    a gap, one more row breaks the tie. Ignore field bounds in this count.
    """
    n = len(pop.keys)
    for field, center in pop.centers("registered").items():
        low = sum(2 * pop.rows[p][field] < center for p in pop.keys)
        high = sum(2 * pop.rows[p][field] > center for p in pop.keys)
        yield (field, center / 2, low, n - low - high, high,
               max(1, n - 2 * low), max(1, n - 2 * high))


def interpolate(value, center2, percent, name):
    if percent == 100:
        return value
    reference = (100 - percent) * center2
    own = percent * value
    if name not in WONDERS:
        # Stock uses ScaledNum. These five blends and all half-medians
        # divide exactly in 1/2048 units. Wonder overrides use __int64.
        model._check_scaled(value * model.SCALE, name)
        model._check_scaled(reference * (model.SCALE // 2), name)
        model._check_scaled(own * model.SCALE, name)
        model._check_scaled((reference + 2 * own) * (model.SCALE // 2), name)
    return model._round_ratio(reference + 2 * own, 200)


def _optional(roster):
    """Projected raw control slots, preserving child-over-parent precedence."""
    result = {}
    for profile, node in roster.nodes.items():
        current = result.get(roster.parents[profile], {}).copy()
        local = controls(child_map(node))
        for group in EXTRA_GROUPS:
            if group[0] in WONDERS or group[0] in CONFIDENCE or group[0] == LOSS:
                for spelling in group:
                    if spelling in local:
                        current[group[0]] = int(local[spelling])
                        break
        result[profile] = current
    return result


def decisions(row, raw, opts):
    stock = {key: row["ContactRands." + key if key == model.TECH_RAND else key]
             for key in model.STOCK_DEFAULTS}
    state = raw._replace(stock=stock)
    values = model.evaluate(state)
    ticks = model.fixed_utilities(state)
    values.update({k + ".ticks": ticks[k] for k in TICKS})
    values["TeamPrideInput"] = "%s %d" % model.pride_component(state)
    values.update({k: opts.get(k, row[source]) for k, source in CONFIDENCE.items()})
    values[LOSS] = opts.get(LOSS, 100)
    return values


class Population:
    def __init__(self, leaders, profiles):
        self.hashes = [sha256(blob).hexdigest() for blob in (leaders, profiles)]
        roster = self.roster = Roster(records(parse(leaders), LEADER), profiles)
        self.masses = selection_masses(roster)
        self.keys = tuple(self.masses["registered"])
        self.rows, self.missing = matrix.read_matrix(roster)
        self.options = _optional(roster)
        self.owners = defaultdict(list)
        for leader, choices in roster.choices.items():
            if leader not in (LEADER_DEFAULT, BARBARIAN):
                for p in dict.fromkeys(p for p, w in choices):
                    if p in self.keys:
                        self.owners[p].append(leader)
        for p in self.keys:
            row = self.rows[p]
            for name in WONDERS:
                row[name] = self.options[p].get(name, row["iWonderConstructRand"])
                if not 0 <= row[name] <= 65535:
                    raise ValueError("unsupported wonder input for " + p)
        self.absent = {group: tuple(p for p in self.keys if group in self.missing[p])
                       for group in matrix.GROUPS}
        self._centers = {}

    def centers(self, policy):
        """Frozen or independent-slot centers, stored doubled for exact ties."""
        if policy not in self._centers:
            weights = integer_masses(self.masses[policy])
            self._centers[policy] = {
                name: twice_median((self.rows[p][name], vote) for p, vote in weights.items())
                for name in OBSERVED}
        return self._centers[policy]

    def blend(self, percent, policy, reference):
        if percent not in BLENDS:
            raise ValueError("unsupported blend")
        centers = dict(reference.centers("registered") if policy == "fixed"
                       else self.centers(policy))
        output = {p: {} for p in self.keys}
        # Native aiDevNull is static, shared between rows and array groups.
        # Start from a fresh XML load for each run. Alternative policies
        # sample missing slots as independent zeroes and never write to them.
        scratch = [0] * 100
        for name, center in centers.items():
            group, index = ARRAY_POS.get(name, (None, None))
            absent = self.absent.get(group, ())
            if absent and policy == "registered" and percent != 100:
                if scratch[index]:
                    center = centers[name] = twice_median(
                        (scratch[index] if group in self.missing[p] else self.rows[p][name], 1)
                        for p in self.keys)
                for p in absent:
                    scratch[index] = interpolate(scratch[index], center, percent, name)
            for p, row in output.items():
                if group in self.missing[p]:
                    row[name] = -1 if group == "MemoryDecays" else 0
                else:
                    row[name] = interpolate(self.rows[p][name], center, percent, name)
        for p, row in output.items():
            row.update(decisions(row, self.roster.states[p], self.options[p]))
        return centers, output

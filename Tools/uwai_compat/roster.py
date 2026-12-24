"""Read a single effective roster and resolve XML inheritance in document order."""

import re

from . import model
from .extra_fields import EXTRA_FIELDS, validate_extra
from .order import ORDER
from .xmlio import parse


LEADER = "LeaderHeadInfo"
PROFILE = "LeaderPersonalityInfo"
LEADER_DEFAULT = "LEADER_DEFAULTS"
PROFILE_DEFAULT = "LEADERPERSONALITY_DEFAULTS"
FIELDS = frozenset(model.FIELDS) | EXTRA_FIELDS
IDENTITY = ("Type", "Description", "Civilopedia", "ArtDefineTag", "Personalities",
            "RandomPersonalityLeaders", "FavoriteCivic", "FavoriteReligion", "Traits",
            "DiplomacyIntroMusicPeace", "DiplomacyMusicPeace", "DiplomacyIntroMusicWar",
            "DiplomacyMusicWar")
RANK = {name: i for i, name in enumerate(ORDER)}
TRADE = "CONTACT_TRADE_TECH"


def number(text):
    if not re.fullmatch(r"[+-]?[0-9]+", text):
        raise ValueError("expected a decimal integer, got %r" % text)
    value = int(text)
    if not -(2 ** 31) <= value < 2 ** 31:
        raise ValueError("integer outside the signed 32-bit range: " + text)
    return value


def child_map(node):
    result = {}
    for child in node.children:
        if child.name in result:
            raise ValueError("duplicate <%s> under <%s>" % (child.name, node.name))
        result[child.name] = child
    return result


def scalar(node):
    if node.children or not node.text.strip():
        raise ValueError("expected a scalar value in <%s>" % node.name)
    return node.text.strip()


def required(fields, name):
    if name not in fields:
        raise ValueError("missing <%s>" % name)
    return scalar(fields[name])


def records(root, kind):
    container = kind + "s"
    if root.name != "Civ4" + container:
        raise ValueError("expected <Civ4%s>, got <%s>" % (container, root.name))
    result = {}
    prefix = "LEADER_" if kind == LEADER else "LEADERPERSONALITY_"
    for group in root.children:
        if group.name != container:
            raise ValueError("unexpected <%s> under <%s>" % (group.name, root.name))
        for record in group.children:
            if record.name != kind:
                raise ValueError("expected <%s>, got <%s>" % (kind, record.name))
            fields = child_map(record)
            key = required(fields, "Type")
            if not key.startswith(prefix) or key.endswith("_DEFAULTS") and key != prefix + "DEFAULTS":
                raise ValueError("unsupported %s Type %r" % (kind, key))
            if key in result:
                raise ValueError("duplicate %s (supply one resolved roster)" % key)
            result[key] = record
    if not result:
        raise ValueError("no %s records" % kind)
    return result


def field_value(name, text):
    if name in model.FIELDS:
        return model.validate_field(name, text)
    return validate_extra(name, text)


def controls(fields):
    result = {}
    for name, node in fields.items():
        if name in FIELDS:
            result[name] = scalar(node)
            field_value(name, result[name])
    return result


def check_names(fields, allowed):
    unknown = set(fields) - set(allowed)
    if unknown:
        raise ValueError("unexpected/misplaced field(s): " + ", ".join(sorted(unknown)))


def check_order(fields):
    indices = [RANK[key] for key in fields]
    if indices != sorted(indices):
        raise ValueError("children do not follow the projected LeaderPersonalityInfo order")


def pairs(node, item, key_tag, value_tag):
    """Preserve sequence, reject malformed keyed entries before using them."""
    result = []
    for child in node.children:
        if child.name != item:
            raise ValueError("unexpected <%s> in <%s>" % (child.name, node.name))
        fields = child_map(child)
        if list(fields) != [key_tag, value_tag]:
            raise ValueError("expected <%s> then <%s> in <%s>" % (key_tag, value_tag, item))
        result.append((required(fields, key_tag), number(required(fields, value_tag))))
    return result


def read_state(fields, parent):
    local = controls(fields)
    stock = {key: scalar(fields[key]) for key in model.STOCK_DEFAULTS if key in fields}
    any_nonzero = False
    if "ContactRands" in fields:
        for key, val in pairs(fields["ContactRands"], "ContactRand", "ContactType", "iContactRand"):
            # The DLL applies keyed writes in order (including repeated entries).
            if key == TRADE:
                stock[key] = val
            any_nonzero |= val != 0
    five = {key: val for key, val in local.items() if key in model.FIELDS}
    return model.read_state(five, stock, parent, has_nonzero_contact=any_nonzero)


def resolve(nodes, defaults, legacy=False):
    states = {}
    parents = {}
    for key, node in nodes.items():
        try:
            fields = child_map(node)
            if legacy:
                check_names(fields, set(ORDER) | set(IDENTITY))
                if any(k in fields for k in ("ParentPersonality", "Personalities", "RandomPersonalityLeaders")):
                    raise ValueError("comparison source must be unsplit leader XML")
            else:
                check_names(fields, ORDER)
                check_order(fields)
            parent = defaults if defaults in states else None
            if "ParentPersonality" in fields:
                parent = scalar(fields["ParentPersonality"])
                if parent not in states or parent == defaults:
                    raise ValueError("parent must be an earlier registered personality: " + parent)
            states[key] = read_state(fields, states.get(parent))
            parents[key] = parent
        except ValueError as exc:
            raise ValueError("%s: %s" % (key, exc)) from exc
    return states, parents


def choices(nodes, profiles):
    selections = {}
    for key, node in nodes.items():
        try:
            fields = child_map(node)
            check_names(fields, IDENTITY)
            local = []
            if "Personalities" in fields:
                local = pairs(fields["Personalities"], "Personality", "PersonalityType", "iWeight")
                for profile, weight in local:
                    # Weight 0: listed, but only assigned through Python, never rolled.
                    if profile not in profiles or profile == PROFILE_DEFAULT or weight < 0:
                        raise ValueError("invalid personality choice %s at weight %d" % (profile, weight))
                if local and not any(weight > 0 for _, weight in local):
                    raise ValueError("no personality choice with a positive weight")
            selections[key] = local or selections.get(LEADER_DEFAULT, [])
            if not selections[key] and key != LEADER_DEFAULT:
                raise ValueError("no effective personality choices")
            if "RandomPersonalityLeaders" in fields:
                for leader, weight in pairs(fields["RandomPersonalityLeaders"],
                                           "RandomPersonalityLeader", "LeaderType", "iWeight"):
                    if leader == "NONE":
                        continue
                    if leader not in nodes or leader == LEADER_DEFAULT or weight < 0:
                        raise ValueError("invalid random personality leader %s at weight %d" % (leader, weight))
        except ValueError as exc:
            raise ValueError("%s: %s" % (key, exc)) from exc
    return selections


class Roster:
    def __init__(self, leaders, personality_bytes):
        self.nodes = records(parse(personality_bytes), PROFILE)
        self.states, self.parents = resolve(self.nodes, PROFILE_DEFAULT)
        self.choices = choices(leaders, self.nodes)
        self.excluded = {PROFILE_DEFAULT}
        self.excluded.update(p for p, _ in self.choices.get("LEADER_BARBARIAN", []))

    def blended(self, percent):
        return model.blend(self.states, percent, self.excluded)

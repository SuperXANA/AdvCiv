"""Decoded stream fields only. No binary save parser, archive access or RNG."""

from copy import deepcopy

from policy import Identity


def assignment(player_version, stored, identity: Identity, source_order=None):
    """Resolve the assigned personality, returning None for empty or dormant slots.

    For ordinal saves the caller must supply the verified original *runtime*
    registry order, without XML defaults. The current XML cannot prove that order.
    """
    if player_version < 25:
        if type(stored) is not int or stored < -1:
            raise ValueError("invalid saved ordinal")
        if stored == -1:
            return None
        prefix = "LEADER_" if player_version < 24 else "LEADERPERSONALITY_"
        if (not isinstance(source_order, (list, tuple)) or stored >= len(source_order)
                or any(not isinstance(k, str) or not k.startswith(prefix)
                       or k.endswith("_DEFAULTS") for k in source_order)
                or len(set(source_order)) != len(source_order)):
            raise ValueError("need the original registry order for this ordinal")
        stored = source_order[stored]
    elif stored == "":
        return None
    elif not isinstance(stored, str) or not stored.startswith("LEADERPERSONALITY_"):
        raise ValueError("expected a saved personality XML type")
    resolved = identity.key(stored)
    return resolved if resolved in identity.live else None


def _rekey(entries, identity, field):
    # Accept decoded pairs before insertion into a map, including repeated keys.
    result = {}
    if isinstance(entries, dict):
        entries = entries.items()
    for pair, value in entries:
        key = identity.pair(pair)
        if field == "history":
            if type(value) is not int or not -10 <= value <= 10:
                raise ValueError("invalid frozen utility")
        elif type(value) is not bool:
            raise ValueError("invalid contact flag")
        if key in result and result[key] != value:
            raise ValueError(f"conflicting {field} entries for {key}")
        result[key] = value
    return result


def restore(game_version, state, identity: Identity, multiplayer=False):
    """Translate CvGame v29 identity fields atomically after decoding the stream.

    None means no local collection. A closed, unpublished result remains pending.
    The caller may retry publication only after the whole translation succeeds.
    """
    if game_version < 29 or multiplayer:
        return None
    if game_version != 29:
        raise ValueError("unknown CvGame save format")
    result = deepcopy(state)
    for field in ("history", "contacts"):
        result[field] = _rekey(result[field], identity, field)
    for plan in result["plans"].values():  # Team keys are not personality IDs.
        plan["personalities"] = identity.pair(plan["personalities"])
    for event in result["events"]:  # Repeated declarations are legitimate.
        event["personalities"] = identity.pair(event["personalities"])
    return result

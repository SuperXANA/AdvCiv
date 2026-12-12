"""Resolve the unblended stock columns of UWAI::applyPersonalityWeight.

The packaged key order is from AdvCiv eb294d19 (CvEnums.h and
CIV4ImprovementInfos.xml). Keep zero-only columns. Array indices are
significant because the native loop aliases missing arrays by index.
"""

from .model import ATTITUDES
from .order import ORDER
from .roster import FIELDS, PROFILE_DEFAULT, child_map, number, pairs, scalar


GROUPS = {
    "Flavors": ("Flavor", "FlavorType", "iFlavor"),
    "ContactRands": ("ContactRand", "ContactType", "iContactRand"),
    "ContactDelays": ("ContactDelay", "ContactType", "iContactDelay"),
    "MemoryDecays": ("MemoryDecay", "MemoryType", "iMemoryRand"),
    "MemoryAttitudePercents": ("MemoryAttitudePercent", "MemoryType", "iMemoryAttitudePercent"),
    "NoWarAttitudeProbs": ("NoWarAttitudeProb", "AttitudeType", "iNoWarProb"),
    "UnitAIWeightModifiers": ("UnitAIWeightModifier", "UnitAIType", "iWeightModifier"),
    "ImprovementWeightModifiers": ("ImprovementWeightModifier", "ImprovementType", "iWeightModifier"),
}


def _keys(prefix, names):
    return tuple(prefix + "_" + suffix for suffix in names.split())


_CONTACTS = _keys("CONTACT", """
    RELIGION_PRESSURE CIVIC_PRESSURE JOIN_WAR STOP_TRADING GIVE_HELP ASK_FOR_HELP
    DEMAND_TRIBUTE OPEN_BORDERS DEFENSIVE_PACT PERMANENT_ALLIANCE PEACE_TREATY
    TRADE_TECH TRADE_BONUS TRADE_MAP""")

_MEMORIES = _keys("MEMORY", """
    DECLARED_WAR DECLARED_WAR_ON_FRIEND HIRED_WAR_ALLY NUKED_US NUKED_FRIEND
    RAZED_CITY RAZED_HOLY_CITY SPY_CAUGHT GIVE_HELP REFUSED_HELP ACCEPT_DEMAND
    REJECTED_DEMAND ACCEPTED_RELIGION DENIED_RELIGION ACCEPTED_CIVIC DENIED_CIVIC
    ACCEPTED_JOIN_WAR DENIED_JOIN_WAR ACCEPTED_STOP_TRADING DENIED_STOP_TRADING
    STOPPED_TRADING STOPPED_TRADING_RECENT HIRED_TRADE_EMBARGO MADE_DEMAND
    CANCELLED_VASSAL_AGREEMENT MADE_DEMAND_RECENT CANCELLED_OPEN_BORDERS
    CANCELLED_DEFENSIVE_PACT TRADED_TECH_TO_US RECEIVED_TECH_FROM_ANY
    VOTED_AGAINST_US VOTED_FOR_US EVENT_GOOD_TO_US EVENT_BAD_TO_US
    LIBERATED_CITIES INDEPENDENCE DECLARED_WAR_RECENT""")

KEYS = {
    "Flavors": _keys("FLAVOR", "MILITARY RELIGION PRODUCTION GOLD SCIENCE CULTURE GROWTH ESPIONAGE"),
    "ContactRands": _CONTACTS,
    "ContactDelays": _CONTACTS,
    "MemoryDecays": _MEMORIES,
    "MemoryAttitudePercents": _MEMORIES,
    "NoWarAttitudeProbs": tuple(key for key in ATTITUDES if key != "NONE"),
    "UnitAIWeightModifiers": _keys("UNITAI", """
        UNKNOWN ANIMAL SETTLE WORKER ATTACK ATTACK_CITY COLLATERAL PILLAGE RESERVE
        COUNTER CITY_DEFENSE CITY_COUNTER CITY_SPECIAL EXPLORE MISSIONARY PROPHET
        ARTIST SCIENTIST GENERAL MERCHANT ENGINEER GREAT_SPY SPY ICBM WORKER_SEA
        ATTACK_SEA RESERVE_SEA ESCORT_SEA EXPLORE_SEA ASSAULT_SEA SETTLER_SEA
        MISSIONARY_SEA SPY_SEA CARRIER_SEA MISSILE_CARRIER_SEA PIRATE_SEA ATTACK_AIR
        DEFENSE_AIR CARRIER_AIR MISSILE_AIR PARADROP ATTACK_CITY_LEMMING"""),
    "ImprovementWeightModifiers": _keys("IMPROVEMENT", """
        LAND_WORKED WATER_WORKED CITY_RUINS GOODY_HUT FARM FISHING_BOATS WHALING_BOATS
        MINE WORKSHOP LUMBERMILL WINDMILL WATERMILL PLANTATION QUARRY PASTURE CAMP
        WELL OFFSHORE_PLATFORM WINERY COTTAGE HAMLET VILLAGE TOWN FORT FOREST_PRESERVE"""),
}


def _scalars():
    omit = FIELDS.union(GROUPS, ("Type", "Description", "ParentPersonality"))
    names = [name for name in ORDER if name not in omit]
    # UWAI.cpp visits the strategic threshold before the two city thresholds.
    strategic = "StrategicBonusRefuseAttitudeThreshold"
    names.remove(strategic)
    names.insert(names.index("CityRefuseAttitudeThreshold"), strategic)
    return tuple(names)


SCALARS = _scalars()
COLUMNS = SCALARS + tuple(group + "." + key for group in GROUPS for key in KEYS[group])


def _initial():
    # CvLeaderPersonalityInfo::read supplies 30 for optional victory weights.
    # Unset mandatory integers use the XML reader's zero recovery value.
    row = dict.fromkeys(COLUMNS, 0)
    for name in SCALARS:
        if name.endswith("VictoryWeight"):
            row[name] = 30
        elif name.endswith("AttitudeThreshold"):
            row[name] = ATTITUDES["NONE"]
    row["CityRefuseAttitudeThreshold"] = ATTITUDES["ATTITUDE_CAUTIOUS"]
    row["NativeCityRefuseAttitudeThreshold"] = ATTITUDES["ATTITUDE_PLEASED"]
    return row


def _overlay(row, absent, fields):
    for name in SCALARS:
        if name not in fields:
            continue
        value = scalar(fields[name])
        if name.endswith("AttitudeThreshold"):
            if value not in ATTITUDES:
                raise ValueError("%s has unknown attitude %r" % (name, value))
            row[name] = ATTITUDES[value]
        else:
            row[name] = number(value)
    for group, tags in GROUPS.items():
        if group not in fields:
            continue
        for key, value in pairs(fields[group], *tags):
            column = group + "." + key
            if column not in row:
                raise ValueError("unknown stock column " + column)
            row[column] = value
            # SetVariableListTagPair retains the allocation once any write
            # is nonzero, even if a later entry clears the same key.
            if value:
                absent.discard(group)


def _check(row, profile):
    # CvInfo_Civilization.cpp, CvLeaderPersonalityInfo::read assertions.
    if row["iLoveOfPeace"] < 0:
        raise ValueError("negative iLoveOfPeace")
    if profile != PROFILE_DEFAULT:
        for key in _CONTACTS:
            if row["ContactRands." + key] < 0:
                raise ValueError("negative ContactRands." + key)
        if row["MemoryAttitudePercents.MEMORY_TRADED_TECH_TO_US"] == -1:
            raise ValueError("unresolved MEMORY_TRADED_TECH_TO_US attitude")


def read_matrix(roster):
    """Return raw rows and unallocated array groups by personality Type.

    Roster already resolved and validated the parent links. Include excluded
    records here because they can supply inherited data. Missing arrays have
    zero placeholders. The caller chooses the observation policy and handles
    scratch storage and getter values (missing MemoryDecays reads as -1).
    """
    rows, missing = {}, {}
    initial = _initial()
    for profile, node in roster.nodes.items():
        parent = roster.parents[profile]
        row = rows.get(parent, initial).copy()
        absent = set(missing.get(parent, GROUPS))
        try:
            _overlay(row, absent, child_map(node))
            _check(row, profile)
        except ValueError as exc:
            raise ValueError("%s: %s" % (profile, exc)) from exc
        rows[profile], missing[profile] = row, absent
    return rows, missing

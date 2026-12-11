"""Reader-accepted bounds for additional controls outside the five UWAI decisions.

These bounds implement CvLeaderHeadInfo::read, readPersonalityValue and
readPersonalityAttitude on the pinned controls branch. A returned number
validates the XML literal. In particular a legacy plea or deterrence value
retains its original spelling and units when transferred.
"""

import re

from .model import ATTITUDES


# Each tuple is one decision, in the reader's local precedence order.
EXTRA_GROUPS = (
    ("iWonderSmallEmpireBuildTurnLimitRand", "iWonderConstructNewbornEmpireRand"),
    ("iWonderPeacefulBuildTurnLimitRand", "iWonderConstructAncientEmpireRand",
     "iWonderConstructAnicentEmpireRand"),
    ("iWonderHighProductiveCityAttemptRand", "iWonderConstructAreaCompetitivenessRand"),
    ("iWonderUnlockTechBonusWeight", "iWonderResearchRand"),
    ("iUWAIWonderOpportunityCostWeight", "iWonderProductionCovetValue"),
    ("iNonEmergencyDraftBaseProb", "iDraftUnitProb"),
    ("iTechGroundbreakerCheckOneIn", "iTechTradingPartnerSearchWeight",
     "iTechGroundbreakerCheckModulus", "iTechTradePossibilityMod"),
    ("iUWAIMilitaryLossProductionPercent", "iUWAIMilitaryOpportunityCostWeight"),
    ("iNuclearDeterrenceStrategyWeight", "iOurWordsAreBackedWithNuclearWeaponsStrategyProb"),
    ("iPleaGrantChancePercent", "iAcceptPleaRequestProb"),
    ("iNuclearProductionTacticalWeight",),
    ("iUWAITotalWarBaseConfidencePercent", "iUWAITotalWarClosebyPersonalConfidence"),
    ("iUWAINavalAttackConfidenceCapBasePercent", "iUWAITotalWarDistantPersonalConfidence"),
    ("iUWAILimitedWarBaseConfidencePercent", "iUWAILimitedWarPersonalConfidence"),
    ("iAreaWanderingDefenderPowerRatio",),
    ("iAtWarAttitudeChange",),
    ("iAtPeaceAttitudeChange",),
    ("NonStrategicBonusRefuseAttitudeThreshold",),
    ("PiracyRaidMaxTargetAttitude", "PiracyRaidThemAttitudeThreshold",
     "PiracyRaidTargetAttitudeThreshold"),
)

EXTRA_FIELDS = frozenset(name for group in EXTRA_GROUPS for name in group)

# Bounds in the DLL are inclusive. The default iMax for the Wonder fields
# is MAX_UNSIGNED_SHORT. The old deterrence and plea readers accept wider
# ranges than their canonical successors.
_BOUNDS = {
    "iWonderSmallEmpireBuildTurnLimitRand": (0, 65535),
    "iWonderPeacefulBuildTurnLimitRand": (0, 65535),
    "iWonderHighProductiveCityAttemptRand": (0, 65535),
    "iWonderUnlockTechBonusWeight": (0, 65535),
    "iUWAIWonderOpportunityCostWeight": (0, 65535),
    "iNonEmergencyDraftBaseProb": (0, 100),
    "iTechGroundbreakerCheckOneIn": (0, 1000),
    "iUWAIMilitaryLossProductionPercent": (0, 200),
    "iNuclearDeterrenceStrategyWeight": (0, 43),
    "iPleaGrantChancePercent": (0, 100),
    "iNuclearProductionTacticalWeight": (0, 1000),
    "iUWAITotalWarBaseConfidencePercent": (0, 1000),
    "iUWAINavalAttackConfidenceCapBasePercent": (0, 1000),
    "iUWAILimitedWarBaseConfidencePercent": (0, 1000),
    "iAreaWanderingDefenderPowerRatio": (0, 1000),
    "iAtWarAttitudeChange": (-100, 100),
    "iAtPeaceAttitudeChange": (-100, 100),
}
_INT_RANGES = {name: _BOUNDS[group[0]] for group in EXTRA_GROUPS
               if group[0] in _BOUNDS for name in group}
_INT_RANGES["iOurWordsAreBackedWithNuclearWeaponsStrategyProb"] = (0, 100)
_INT_RANGES["iAcceptPleaRequestProb"] = (0, 2147483647)


def validate_extra(name, text):
    """Return the XML value in its source units, raising ValueError on invalid input."""
    if name not in EXTRA_FIELDS:
        raise ValueError("Unknown additional personality field %s" % name)
    value = (text or "").strip(" \t\r\n")
    if name not in _INT_RANGES:
        if value not in ATTITUDES:
            raise ValueError("%s requires NONE or a stock ATTITUDE_* token" % name)
        return ATTITUDES[value]
    if not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError("%s requires an XML integer" % name)
    lo, hi = _INT_RANGES[name]
    number = int(value)
    if not lo <= number <= hi:
        raise ValueError("%s must be in %s..%s" % (name, lo, hi))
    return number

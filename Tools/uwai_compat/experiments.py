"""Reproducible hypothetical XML additions to the 3127e5ca MLPCiv roster.

All writes are to new in-memory XML trees. Pass the resulting documents
through the same Roster loader used for manually staged XML pairs.
"""

from xml.etree import ElementTree as ET

from .matrix import GROUPS
from .order import ORDER


PIN = "3127e5caf0231a839956b6d6efe51d76aada77d6"
EXPECTED = [
    "87ce15d039baee513befdd7c4520f56349e2661bbf6227b9fe60002789fcaa98",
    "fd2c4eaa9f2eecac96c372af3e1ce866e92179588364e576ae2d72196b7aa49f",
]
NAMES = ("AQASHA", "NERATH", "RUSA")
PREFIX = "LEADERPERSONALITY_"
EXAMPLES = {
    "six_duplicates": "Each of Aqasha, Nerath and Rusa gains two exact inherited copies at equal weight.",
    "unused_parent": "Register an unused template inheriting Aqasha. No identity links change.",
    "strategic_equal": "Three distinct strategies, each as likely as its original.",
    "strategic_weighted": "Original to new weights are 1 to 9 for Aqasha, 1 to 1 for Nerath and 9 to 1 for Rusa.",
    "strategic_reversed": "Swap the strategic weights for Aqasha and Rusa, keeping the XML profiles identical.",
    "strategic_rescaled": "Multiply both Aqasha weights in the weighted scenario by 10. Her odds stay the same.",
    "six_peace": "Add two peace-oriented choices per focal leader, each at weight 1.",
    "fifteen_peace": "Stress case with five peace-oriented choices per focal leader, each at weight 1.",
    "override_chain": "A template and child exercise inherited explicit zero, a partial draft and keyed contacts.",
}


def _tree(raw):
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    return root


def _record(container, profile, parent, changes):
    record = ET.SubElement(container, "LeaderPersonalityInfo")
    ET.SubElement(record, "Type").text = profile
    ET.SubElement(record, "ParentPersonality").text = parent
    for name in sorted(changes, key=ORDER.index):
        field = ET.SubElement(record, name)
        if name not in GROUPS:
            field.text = str(changes[name])
            continue
        entry, key, value = GROUPS[name]
        for k, v in changes[name].items():
            item = ET.SubElement(field, entry)
            ET.SubElement(item, key).text = k
            ET.SubElement(item, value).text = str(v)


def experiment(blobs, scenario):
    if scenario not in EXAMPLES:
        raise ValueError("unknown experiment " + scenario)
    leaders, profiles = map(_tree, blobs)
    choices = {leader.findtext("Type"): leader.find("Personalities") for leader in leaders[0]}

    def add(name, suffix, changes, weights=(1, 1), parent=None):
        profile = PREFIX + name + "_" + suffix
        _record(profiles[0], profile, parent or PREFIX + name, changes)
        if weights:
            links = choices["LEADER_" + name]
            links[0].find("iWeight").text = str(weights[0])
            link = ET.SubElement(links, "Personality")
            ET.SubElement(link, "PersonalityType").text = profile
            ET.SubElement(link, "iWeight").text = str(weights[1])
        return profile

    if scenario == "six_duplicates":
        for name in NAMES:
            for suffix in ("COPY_A", "COPY_B"):
                add(name, suffix, {})
    elif scenario == "unused_parent":
        add("AQASHA", "TEMPLATE", {}, None)
    elif scenario.startswith("strategic_"):
        weights = {
            "strategic_equal": ((1, 1), (1, 1), (1, 1)),
            "strategic_weighted": ((1, 9), (1, 1), (9, 1)),
            "strategic_reversed": ((9, 1), (1, 1), (1, 9)),
            "strategic_rescaled": ((10, 90), (1, 1), (9, 1)),
        }[scenario]
        # Synthetic test strategies, independent of character canon.
        for i, name in enumerate(NAMES):
            add(name, ("CULTURE", "TOTAL_WAR", "BORDER_WAR")[i], {
                "iBasePeaceWeight": (8, 1, 4)[i],
                "iRefuseToTalkWarThreshold": (5, 12, 9)[i],
                "iMaxWarRand": (300, 50, 275)[i],
                "iLimitedWarRand": (160, 150, 50)[i],
                "iLimitedWarPowerRatio": (95, 100, 135)[i],
                "iDogpileWarRand": (100, 40, 120)[i],
                "iMakePeaceRand": (10, 90, 30)[i],
                "iCultureVictoryWeight": (70, 10, 20)[i],
                "iConquestVictoryWeight": (0, 65, 25)[i],
                "iDominationVictoryWeight": (5, 55, 30)[i],
                "iDiplomacyVictoryWeight": (60, 5, 40)[i],
                "NoWarAttitudeProbs": {"ATTITUDE_ANNOYED": (30, 0, 0)[i],
                                       "ATTITUDE_CAUTIOUS": (90, 20, 40)[i]},
                "ContactRands": {"CONTACT_TRADE_TECH": (2, 10, 5)[i]},
            }, weights[i])
    elif scenario in ("six_peace", "fifteen_peace"):
        for name in NAMES:
            for i in range(2 if scenario == "six_peace" else 5):
                add(name, "TRUCE_%d" % (i + 1), {
                    "iBasePeaceWeight": (7, 9, 6, 8, 10)[i],
                    "iMaxWarRand": (250, 350, 225, 300, 400)[i],
                    "iLimitedWarRand": (160, 180, 140, 170, 200)[i],
                    "iMakePeaceRand": (20, 10, 30, 20, 5)[i],
                    "iDominationVictoryWeight": (10, 5, 15, 10, 0)[i],
                    "iDiplomacyVictoryWeight": (55, 65, 40, 60, 70)[i],
                    "NoWarAttitudeProbs": {"ATTITUDE_ANNOYED": 30, "ATTITUDE_CAUTIOUS": 90},
                })
    else:
        parent = add("RUSA", "TEMPLATE", {
            "iUWAIWarPridePercent": 0, "iUWAIAllyLossConcernPercent": 0,
            "iUWAIBaseVengefulNemesisWeight": 2, "iUWAILimitedWarBaseConfidencePercent": 115,
            "iUWAIWonderOpportunityCostWeight": 40,
            "ContactRands": {"CONTACT_TRADE_TECH": 1},
        }, None)
        add("RUSA", "CUSTOM", {"iRefuseToTalkWarThreshold": 12, "iMakePeaceRand": 100,
                               "ContactRands": {"CONTACT_GIVE_HELP": 2}}, parent=parent)
    return tuple(ET.tostring(tree, encoding="utf-8") for tree in (leaders, profiles))

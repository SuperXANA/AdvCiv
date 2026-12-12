#!/usr/bin/env python3
"""Compare two split UWAI rosters or replay the pinned MLPCiv experiments offline."""

import argparse
import json
from pathlib import Path
import sys

from uwai_compat.experiments import EXAMPLES, EXPECTED, PIN, experiment
from uwai_compat.impact import BLENDS, POLICIES, STOCK, Population
from uwai_compat.report import Reference, Report


def read_pair(paths):
    return tuple(path.read_bytes() for path in paths)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate reference key " + key)
        result[key] = value
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("leaders", type=Path, help="baseline CIV4LeaderHeadInfos.xml")
    cli.add_argument("personalities", type=Path, help="baseline CIV4LeaderPersonalityInfos.xml")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--after", type=Path, nargs=2, metavar=("LEADERS", "PROFILES"),
                      help="a second complete split XML pair, in the same order")
    mode.add_argument("--mlpciv-examples", action="store_true",
                      help="simulate nine authoring scenarios on the exact MLPCiv 3127e5ca pair")
    cli.add_argument("--reference", type=Path, help="reuse reference.json from an earlier run")
    cli.add_argument("--out", type=Path, required=True, help="new directory for all results")
    args = cli.parse_args()
    try:
        if args.out.exists():
            raise ValueError("choose a fresh output directory")
        raw = read_pair([args.leaders, args.personalities])
        base = Population(*raw)
        if args.mlpciv_examples and base.hashes != EXPECTED:
            raise ValueError("examples require exact MLPCiv blobs at " + PIN)
        reference = (Reference(json.loads(args.reference.read_text(encoding="utf-8"),
                                          object_pairs_hook=unique_keys))
                     if args.reference else Reference.freeze(base))
        report = Report(base, reference)
        if args.after:
            report.add("candidate", "Compare the supplied XML pairs by personality Type.",
                       read_pair(args.after))
        else:
            for key, description in EXAMPLES.items():
                report.add(key, description, experiment(raw, key))
        report.save(args.out)
        print("Compared %d original profiles across %d stock fields, %d scenarios, "
              "%d policies and %d blends." % (len(base.keys), len(STOCK),
                                              len(report.data["runs"]), len(POLICIES), len(BLENDS)))
        print("Open", args.out / "explorer.html")
    except (ValueError, OSError) as exc:
        print("UWAIRosterImpact: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Validate and stage experimental XML for AdvCiv leader personality variants."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from uwai_compat import model
from uwai_compat.extra_fields import EXTRA_GROUPS
from uwai_compat.order import ORDER
from uwai_compat.roster import (
    FIELDS, IDENTITY, LEADER, LEADER_DEFAULT, PROFILE, PROFILE_DEFAULT, Roster,
    check_names, child_map, controls, field_value, records, resolve, scalar,
)
from uwai_compat.xmlio import parse, patch


def read_xml(path):
    try:
        return parse(path.read_bytes())
    except ValueError as exc:
        raise ValueError("%s: %s" % (path, exc)) from exc


def json_print(value):
    print(json.dumps(value, indent=2, ensure_ascii=True))


def describe(state):
    return {"decisions": model.evaluate(state), "fixed_utility_ticks": model.fixed_utilities(state),
            "team_pride_input": model.pride_component(state),
            "effective_stock": state.stock, "resolved_overrides": state.overrides}


def validate(args, roster):
    states = roster.blended(args.blend)
    profiles = {key: dict(describe(state), inherits=roster.parents[key],
                          local_controls=controls(child_map(roster.nodes[key])))
                for key, state in states.items()}
    if args.report:
        json_print({"blend_percent": args.blend, "profiles": profiles, "choices": roster.choices})
    else:
        print("Validated %d leader records, %d personality records, %d decision profiles at %d%%."
              % (len(roster.choices), len(states), len(states) - (PROFILE_DEFAULT in states), args.blend))


def single_target(roster, key):
    if key not in roster.choices:
        raise ValueError("missing destination leader " + key)
    if key == LEADER_DEFAULT:
        return PROFILE_DEFAULT
    targets = {name for name, _ in roster.choices[key]}
    if len(targets) != 1:
        raise ValueError("%s has multiple variants; address a personality Type explicitly" % key)
    target = targets.pop()
    if any(candidate == target for other, pairs in roster.choices.items()
           for candidate, _ in pairs if other != key):
        raise ValueError("%s selects shared %s; address its personality Type explicitly" % (key, target))
    return target


def detect_collision(key, incoming, old):
    # Paired drafts can be intentional latent state for descendants. Allow a
    # complete source record to carry both. Never silently shadow a partial overlay.
    for group in EXTRA_GROUPS:
        new = [name for name in group if name in incoming]
        existing = [name for name in group if name in old and name not in incoming]
        if new and existing:
            raise ValueError("%s: %s overlaps existing spelling %s; reconcile the source group explicitly"
                             % (key, new[0], existing[0]))
    for direct in model.CANONICAL:
        aliases = {k for k, v in model.ALIASES.items() if v == direct}
        if direct in incoming and (aliases & old.keys()) - incoming.keys():
            raise ValueError("%s: %s overlaps an existing draft; provide the intended local group" %
                             (key, direct))
        if aliases & incoming.keys() and direct in old and direct not in incoming:
            raise ValueError("%s: existing %s masks the supplied draft" % (key, direct))


def plan_transfer(settings, roster, replace):
    legacy = settings.name == "Civ4LeaderHeadInfos"
    nodes = records(settings, LEADER if legacy else PROFILE)
    planned = {}
    for key, record in nodes.items():
        try:
            fields = child_map(record)
            if legacy:
                variant_fields = {"Personalities", "RandomPersonalityLeaders", "ParentPersonality"}
                allowed = (set(IDENTITY) | set(ORDER)) - variant_fields
            else:
                allowed = FIELDS | {"Type"}
            check_names(fields, allowed)
            incoming = controls(fields)
            if not incoming and legacy:
                continue  # An unmodified leader in a full source roster.
            if not incoming:
                raise ValueError("personality sidecar contains no settings")
            target = single_target(roster, key) if legacy else key
            if target not in roster.nodes:
                raise ValueError("missing destination personality " + target)
            old = controls(child_map(roster.nodes[target]))
            detect_collision(target, incoming, old)
            changes = {}
            for name, val in incoming.items():
                if name in old:
                    if field_value(name, val) == field_value(name, old[name]):
                        continue
                    if not replace:
                        raise ValueError("%s already has %s=%s; use --replace for a reviewed change"
                                         % (target, name, old[name]))
                changes[name] = val
            planned[target] = changes
        except ValueError as exc:
            raise ValueError("%s: %s" % (key, exc)) from exc
    if not planned:
        raise ValueError("no recognized additional personality settings to transfer")
    return planned


def save_new(path, data):
    # A complete sibling temporary file is linked into place without overwriting
    # an existing name, including any input alias, symlink or concurrent output.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".uwai-")
    try:
        with os.fdopen(fd, "wb") as dest:
            dest.write(data)
            dest.flush()
            os.fsync(dest.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)


def transfer(args, leaders, raw, roster):
    planned = plan_transfer(read_xml(args.settings), roster, args.replace)
    updated = patch(raw, [(roster.nodes[key], new) for key, new in planned.items()], ORDER)
    after = Roster(leaders, updated)
    # Postcondition: the intended local data was actually written, including a
    # literal override that happens to equal today's inherited value.
    for key, changes in planned.items():
        fields = child_map(after.nodes[key])
        for name, value in changes.items():
            if scalar(fields[name]) != value:
                raise ValueError("%s: failed to stage %s" % (key, name))
    changed = {key for key, new in planned.items() if new}
    affected = set(changed)
    for key, parent in after.parents.items():
        if parent in affected:
            affected.add(key)
    if args.out:
        save_new(args.out, updated)
    json_print({"output": str(args.out) if args.out else None,
                "local_changes": planned,
                "profiles_in_changed_inheritance_chains": sorted(affected),
                "leaders_selecting_these_profiles": [
                    key for key, choices in after.choices.items()
                    if any(p in affected for p, _ in choices)]})


def compare(args, roster):
    src_nodes = records(read_xml(args.legacy), LEADER)
    old_states, _ = resolve(src_nodes, LEADER_DEFAULT, legacy=True)
    if old_states.keys() != roster.choices.keys():
        differing = sorted(set(old_states) ^ set(roster.choices))
        raise ValueError("leader Type sets differ: " + ", ".join(differing))
    matches = {}
    for key, choices in roster.choices.items():
        if key == LEADER_DEFAULT:
            if PROFILE_DEFAULT not in roster.states:
                raise ValueError("missing personality defaults for comparison")
            matches[key] = PROFILE_DEFAULT
        else:
            targets = {p for p, _ in choices}
            if len(targets) != 1:
                raise ValueError("%s: comparison requires one distinct personality per leader" % key)
            matches[key] = targets.pop()
    mismatches = []
    blends = args.blend if args.blend is not None else [0, 50, 100]
    for weight in dict.fromkeys(blends):
        old = model.blend(old_states, weight, {LEADER_DEFAULT, "LEADER_BARBARIAN"})
        new = roster.blended(weight)
        for key, profile in matches.items():
            left, right = old[key], new[profile]
            values = model.evaluate(left)
            current = model.evaluate(right)
            for name, value in values.items():
                if value != current[name]:
                    mismatches.append((weight, key, profile, name, value, current[name]))
            ticks = model.fixed_utilities(left)
            new_ticks = model.fixed_utilities(right)
            for name, value in ticks.items():
                if value != new_ticks[name]:
                    mismatches.append((weight, key, profile, name + "_ticks", value, new_ticks[name]))
            a, b = model.pride_component(left), model.pride_component(right)
            if a != b:
                mismatches.append((weight, key, profile, "team_pride_input", a, b))
    json_print({"matched_records": len(matches), "blend_percents": blends, "mismatches": mismatches})
    return int(bool(mismatches))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cli = parser.add_subparsers(dest="command", required=True)
    check = cli.add_parser("validate", help="check projected authoring rules and resolve the roster")
    stage = cli.add_parser("transfer", help="preview a transfer or stage a new output file")
    diff = cli.add_parser("compare", help="compare five decisions and team pride inputs by leader Type")
    diff.add_argument("legacy", type=Path, help="corresponding unsplit leader XML")
    for cmd in (check, stage, diff):
        cmd.add_argument("leaders", type=Path, help="already-migrated leader identity XML")
        cmd.add_argument("personalities", type=Path, help="existing personality variant XML")
    check.add_argument("--report", action="store_true", help="emit per-profile JSON")
    check.add_argument("--blend", type=int, default=100, metavar="PERCENT")
    diff.add_argument("--blend", type=int, action="append", metavar="PERCENT",
                      help="repeatable; default compares 0, 50 and 100")
    stage.add_argument("settings", type=Path, help="leader XML or Type-keyed personality sidecar")
    stage.add_argument("--replace", action="store_true", help="allow changes to existing same-name values")
    stage.add_argument("--out", type=Path, help="publish a new staged personality XML at this path")
    args = parser.parse_args()
    try:
        leaders = records(read_xml(args.leaders), LEADER)
        raw = args.personalities.read_bytes()
        roster = Roster(leaders, raw)
        if args.command == "validate":
            validate(args, roster)
        elif args.command == "transfer":
            transfer(args, leaders, raw, roster)
        else:
            return compare(args, roster)
    except (ValueError, OSError) as exc:
        print("UWAIPersonalityCompat: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

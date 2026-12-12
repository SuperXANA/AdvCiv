"""Portable center table, compact per-profile data and flat comparison exports."""

import csv
import json
import re

from . import model
from .dashboard import write_dashboard
from .impact import (BLENDS, FIELDS, OBSERVED, POLICIES, STOCK, WONDERS,
                     Population, sensitivity)
from .roster import child_map, controls


class Reference:
    """A versioned snapshot of values, independent of later XML edits."""
    FORMAT = "uwai-reference-v1"

    def __init__(self, data):
        if not isinstance(data, dict) or data.get("format") != self.FORMAT:
            raise ValueError("expected " + self.FORMAT)
        centers = data.get("twice_median")
        if not isinstance(centers, dict) or set(centers) != set(OBSERVED):
            raise ValueError("reference must contain every expected median exactly once")
        for name, value in centers.items():
            limit = 65535 if name in WONDERS else 1048575
            lower = 0 if name in WONDERS else -1048576
            if type(value) is not int or not 2 * lower <= value <= 2 * limit:
                raise ValueError("bad reference median for " + name)
        hashes = data.get("sha256")
        if (not isinstance(hashes, list) or len(hashes) != 2 or
                not all(isinstance(s, str) and re.fullmatch("[a-f0-9]{64}", s) for s in hashes)):
            raise ValueError("expected two source hashes in reference")
        self.data = data

    @classmethod
    def freeze(cls, pop):
        return cls({"format": cls.FORMAT, "sha256": pop.hashes,
                    "contributors": list(pop.keys), "twice_median": pop.centers("registered")})

    def centers(self, policy):
        return self.data["twice_median"]


def _members(pop):
    return {
        "sha256": pop.hashes,
        "choices": pop.roster.choices,
        "excluded": sorted(pop.roster.excluded),
        "profiles": {p: {
            "owners": pop.owners[p], "parent": pop.roster.parents[p],
            "unallocated": sorted(pop.missing[p]),
            "local_controls": controls(child_map(pop.roster.nodes[p])),
            "five_resolved_overrides": pop.roster.states[p].overrides,
            "masses": {name: str(mass[p]) for name, mass in pop.masses.items()},
        } for p in pop.keys},
    }


class Report:
    def __init__(self, base, reference):
        self.base = base
        self.reference = reference
        self.ids = {}
        self.data = {"fields": FIELDS, "blends": BLENDS, "policies": POLICIES,
                     "profiles": {}, "scenarios": {}, "vectors": [], "runs": {}}
        self.metadata = {"before": _members(base), "after": {}}
        self.summary = []
        self.medians = []
        self.changes = []
        self.before = {(b, p): self.snapshot(base, b, p) for b in BLENDS for p in POLICIES}

    def vector(self, values):
        if values not in self.ids:
            self.ids[values] = len(self.ids)
            self.data["vectors"].append(values)
        return self.ids[values]

    def snapshot(self, pop, percent, policy):
        centers, profiles = pop.blend(percent, policy, self.reference)
        m = self.vector(tuple(centers[k] / 2 if k in centers else None for k in FIELDS))
        return m, {k: self.vector(tuple(row[f] for f in FIELDS)) for k, row in profiles.items()}

    def add(self, key, description, blobs):
        after = Population(*blobs)
        self.metadata["after"][key] = _members(after)
        self.data["scenarios"][key] = description
        for pop in (self.base, after):
            for profile in pop.keys:
                names = self.data["profiles"].setdefault(profile, [])
                names.extend(o for o in pop.owners[profile] if o not in names)
        common = [p for p in self.base.keys if p in after.rows and p not in after.roster.excluded]
        if not common:
            raise ValueError("no eligible profile Types in common")
        # Separately count profiles whose modeled raw inputs still agree,
        # even when the caller supplies a manually edited candidate pair.
        unchanged = {p for p in common if self.base.rows[p] == after.rows[p]
                     and self.base.missing[p] == after.missing[p]
                     and self.base.roster.states[p] == after.roster.states[p]
                     and self.base.options[p] == after.options[p]}
        runs = self.data["runs"][key] = {}
        vectors = self.data["vectors"]
        for b in BLENDS:
            batch = runs[str(b)] = {}
            for policy in POLICIES:
                left, before = self.before[b, policy]
                right, current = self.snapshot(after, b, policy)
                shifted = 0
                for i, field in enumerate(OBSERVED):
                    x, y = vectors[left][i], vectors[right][i]
                    self.medians.append((key, policy, b, field, x, y, y - x))
                    shifted += int(x != y and i < len(STOCK))
                changed, decisions, spillover = set(), set(), set()
                counts = dict.fromkeys(model.CANONICAL, 0)
                cells = 0
                for profile in common:
                    a, z = before[profile], current[profile]
                    if a == z:
                        continue
                    affected = set()
                    for i, (x, y) in enumerate(zip(vectors[a], vectors[z])):
                        if x == y:
                            continue
                        name = FIELDS[i]
                        self.changes.append((key, policy, b, profile, int(profile in unchanged),
                                             name, x, y))
                        if i < len(STOCK):
                            changed.add(profile)
                            cells += 1
                            if profile in unchanged:
                                spillover.add(profile)
                        # The same nominal percent can hide a one-tick change
                        # or a different contribution to the team's pride.
                        control = model.PRIDE if name == "TeamPrideInput" else name.split(".")[0]
                        if control in counts:
                            affected.add(control)
                    for control in affected:
                        counts[control] += 1
                    if affected:
                        decisions.add(profile)
                batch[policy] = dict(median_before=left, median_after=right, before=before,
                                     after=current, changed_medians=shifted,
                                     changed_profiles=len(changed), changed_stock_cells=cells)
                self.summary.append((key, policy, b, len(self.base.keys), len(after.keys),
                                     len(common), len(unchanged), shifted, len(changed), cells,
                                     len(spillover), len(decisions), *counts.values()))

    def save(self, directory):
        directory.mkdir()
        tables = {
            "median-changes": (("scenario", "policy", "field", "before", "after", "delta"),
                               dict.fromkeys(row[:2] + row[3:] for row in self.medians if row[-1])),
            "sensitivity": (("field", "median", "below", "equal", "above",
                             "minimum_lower_additions", "minimum_higher_additions"),
                            sensitivity(self.base)),
            "summary": (("scenario", "policy", "blend", "eligible_before", "eligible_after",
                         "matched", "same_modeled_inputs", "stock_medians_moved", "profiles_changed",
                         "stock_cells_changed", "same_input_profiles_affected",
                         "profiles_with_changed_decisions", *model.CANONICAL), self.summary),
            "medians": (("scenario", "policy", "blend", "field", "before", "after", "delta"),
                        self.medians),
            "changes": (("scenario", "policy", "blend", "profile", "same_modeled_inputs",
                         "field", "before", "after"), self.changes),
        }
        for table, (header, rows) in tables.items():
            with (directory / (table + ".csv")).open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(header)
                writer.writerows(rows)
        for name, value in (("reference", self.reference.data), ("membership", self.metadata),
                            ("values", self.data)):
            with (directory / (name + ".json")).open("w", encoding="utf-8") as stream:
                json.dump(value, stream, allow_nan=False, indent=2 if name == "reference" else None,
                          separators=(",", ": "))
                stream.write("\n")
        write_dashboard(directory / "explorer.html", self.data)

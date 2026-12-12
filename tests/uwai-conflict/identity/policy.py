"""Offline identity rules. Character IDs in lore never pass through this module."""

from dataclasses import dataclass
import re

from identity_map import load_manifest


def token(value):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"invalid identity or game ID {value!r}")
    return value


def _personality(key):
    if key == "LEADERPERSONALITY_DEFAULTS" or not re.fullmatch(
            r"LEADERPERSONALITY_[A-Z0-9_]+", token(key)):
        raise ValueError(f"invalid personality {key!r}")


class Identity:
    """Resolve only the frozen split and reviewed, one-to-one rename chains."""

    def __init__(self, live=None, renames=(), parents=None):
        original = load_manifest()
        roots = set(original.values())
        self.live = frozenset(roots if live is None else live)
        for key in self.live:
            _personality(key)
        self.parents = dict(parents or {})  # behavioral relation only
        edges = {}
        for old, new in renames:
            _personality(old)
            _personality(new)
            if old in self.live or old in edges or new in roots or new in edges.values():
                raise ValueError(f"ambiguous rename {old} -> {new}")
            edges[old] = new
        self.aliases = {}
        for source in edges:
            seen = set()
            end = source
            while end in edges:
                if end in seen:
                    raise ValueError(f"rename cycle at {end}")
                seen.add(end)
                end = edges[end]
            if end not in self.live:
                raise ValueError(f"missing rename destination {end}")
            self.aliases[source] = end
        for legacy, first in original.items():
            end = self.key(first)
            if end in self.live:
                self.aliases[legacy] = end

    def key(self, value):
        # An unmapped ID remains recoverable, but cannot be queried as a live variant.
        return self.aliases.get(token(value), value)

    def pair(self, pair):
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f"invalid personality pair {pair!r}")
        a, b = pair
        return self.key(a), self.key(b)

    def require_live(self, pair):
        if len(pair) != 2 or not set(pair) <= self.live:
            raise ValueError(f"expected two active canonical personality IDs, got {pair!r}")

    def check_seed(self, pair, donor):
        self.require_live(pair)
        self.require_live(donor)
        if pair == donor or any(c != p and self.parents.get(c) != p
                                for c, p in zip(pair, donor)):
            raise ValueError("each changed endpoint needs its explicit direct behavior parent")


@dataclass(frozen=True)
class Archive:
    games: frozenset
    scores: dict   # (game, agent, target) -> bounded score, including peace
    wars: dict     # (game, event_index) -> (agent, target, ...all other fields)

    def resolve(self, ids):
        votes = {}
        for (game, a, b), score in self.scores.items():
            k = (game,) + ids.pair((a, b))
            if votes.setdefault(k, score) != score:
                raise ValueError(f"conflicting votes for {k!r}")
        events = {k: ids.pair(v[:2]) + v[2:] for k, v in self.wars.items()}
        return Archive(self.games, votes, events)

    def dormant(self, ids):
        keys = {p for row in self.scores for p in row[1:]}
        keys.update(p for event in self.wars.values() for p in event[:2])
        return sorted(keys - ids.live)

    def evidence(self, pair, current="", seed=None):
        """One vote per game. A seed is one explicit donor pair and a closed ID list."""
        votes = {g: s for (g, a, b), s in self.scores.items()
                 if (a, b) == pair and g != current}
        if seed is None:
            return votes
        donor, cohort = seed
        if not cohort or not cohort <= self.games:
            raise ValueError("seed cohort must name known completed games")
        # No score after a recorded war means unknown, not permission to substitute.
        blocked = {g for (g, _), event in self.wars.items()
                   if event[:2] in (pair, pair[::-1])}
        for game in cohort - blocked - {current}:
            key = (game,) + donor
            if key in self.scores:
                votes.setdefault(game, self.scores[key])  # direct zero also wins
        return votes


def weighted(total, games, percent):
    """Mirror RememberedConflictStore::weightedUtility and its signed-wide limits."""
    weight = min(100, max(0, percent))
    limit = (1 << 63) - 1
    if not games and not total:
        return 0
    if (games <= 0 or games > limit // 100 or abs(total) > games * 50
            or abs(total) * weight > limit):
        raise ValueError("invalid or overflowing remembered utility")
    denominator = games * 100
    q, r = divmod(abs(total) * weight, denominator)
    magnitude = min(10, q + (r >= denominator - r))
    return -magnitude if total < 0 else magnitude


def summary(votes, percent):
    count, total = len(votes), sum(votes.values())
    return dict(games=count, total=total, utility=weighted(total, count, percent))

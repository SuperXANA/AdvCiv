"""Optional full-matrix check using a read-only checkout of the original MLPCiv split."""

import argparse
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from demo import A, N, FIRE, ICE, schema, complete
from experiment import offline, read_archive
from identity_map import load_manifest, live_catalog, extract, MANIFEST
from policy import Identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="MLPCiv Assets/XML/Civilizations at 3127e5ca")
    xml = parser.parse_args().xml.resolve()
    if extract(xml) != MANIFEST.read_text(encoding="ascii"):
        raise ValueError("unexpected original identity map")
    original = load_manifest()
    live, parents = live_catalog(xml)
    ids = Identity(live, parents=parents)
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "Legacy Copy.sqlite"
        dest = Path(tmp) / "First Pass.sqlite"
        again = Path(tmp) / "Second Pass.sqlite"
        with closing(sqlite3.connect(str(source), isolation_level=None)) as db:
            schema(db)
            rows = [(a, b, i % 101 - 50) for i, (a, b) in enumerate(product(original, repeat=2))]
            complete(db, "0" * 32, rows)
            complete(db, "1" * 32, [(A, N, 40), (FIRE, ICE, 40), (ICE, A, 0)])
        before = source.read_bytes()
        command = [sys.executable, str(Path(__file__).with_name("experiment.py")), str(source),
                   "--output", str(dest), "--xml", str(xml), "--pair", FIRE, ICE]
        report = json.loads(subprocess.check_output(command))
        if source.read_bytes() != before or report["equal_collisions"] != 1:
            raise ValueError("source changed or alias collision not accounted for")
        with closing(sqlite3.connect(str(dest), isolation_level=None)) as db:
            data = read_archive(db)
            if len(data.scores) != len(rows) + 2 or data.dormant(ids):
                raise ValueError("missing votes or unrecognized identities")
            for a, b, score in rows:
                if data.scores["0" * 32, original[a], original[b]] != score:
                    raise ValueError(f"changed score for {a} -> {b}")
        if offline(dest, ids, again)["rekeyed_scores"] or again.read_bytes() != dest.read_bytes():
            raise ValueError("second migration changed the archive")
    print(f"Verified {len(rows)} ordered pairs, mixed identifiers and a byte-identical second pass.")


if __name__ == "__main__":
    main()

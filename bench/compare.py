"""Replay the deterministic checks over saved decisions without resampling a model."""

import json
import sys
from pathlib import Path

from delta.checks import checked

from .cases import CASES, corpus
from .run import score


def retrieval():
    search = corpus()
    for k in (1, 3, 5):
        for method in ("bm25", "char", "fusion"):
            hits = total = 0
            for _, a, b in CASES:
                pool = search.shared([a[0], b[0]], method, k)
                for _, _, ref in (a, b):
                    if ref:
                        hits += any(p.id == ref for p in pool)
                        total += 1
            print(f"{method} @{k}: {hits}/{total}")


if __name__ == "__main__":
    retrieval()
    paths = [Path(a) for a in sys.argv[1:]] or sorted(
        Path(__file__).parent.glob("*.json")
    )
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        print(path.name, data["model"], "\n  Original", score(data["cases"]))
        print("  Checked", score([checked(c) for c in data["cases"]]))

"""Document retrieval only. Downloads the official dataset, never extracts files to disk."""

import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path

import httpx

from delta.retrieve import Passage, Search

URL = "https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz"
SHA = "11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be"


def dataset(path):
    buf = (
        path.read_bytes()
        if path
        else httpx.get(URL, timeout=90, follow_redirects=True)
        .raise_for_status()
        .content
    )
    if hashlib.sha256(buf).hexdigest() != SHA:
        raise ValueError(
            "Different SciFact release. Check the archive version before comparing scores."
        )
    with tarfile.open(fileobj=io.BytesIO(buf), mode="r:gz") as archive:
        docs, claims = [
            [
                json.loads(line)
                for line in archive.extractfile("data/" + name + ".jsonl")
            ]
            for name in ("corpus", "claims_dev")
        ]
    rows = [
        Passage(str(d["doc_id"]), "", 1, d["title"] + " " + " ".join(d["abstract"]))
        for d in docs
    ]
    return Search(rows), claims


def measure(search, claims):
    data = {
        "split": "SciFact dev",
        "archive_sha256": SHA,
        "documents": len(search.rows),
        "claims": len(claims),
        "queries_with_gold_evidence": sum(bool(c["evidence"]) for c in claims),
    }
    for method in ("bm25", "char", "fusion"):
        hits = {1: 0, 5: 0, 10: 0}
        rr = 0
        for c in claims:
            if not c["evidence"]:
                continue
            ranking = search.shared([c["claim"]], method, k=10)
            rank = next(
                (i for i, p in enumerate(ranking, 1) if p.id in c["evidence"]), None
            )
            if rank:
                rr += 1 / rank
                for k in hits:
                    hits[k] += rank <= k
        data[method] = {
            "hit_counts": hits,
            "MRR@10": round(rr / data["queries_with_gold_evidence"], 5),
        }
        print(method, data[method], flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    stats = measure(*dataset(args.archive))
    print(stats)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")

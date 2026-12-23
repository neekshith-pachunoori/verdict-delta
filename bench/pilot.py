"""Isolate verification on a fixed, balanced sample of single-sentence SciFact rationales."""

import argparse
import hashlib
import json
import tarfile
from pathlib import Path

from delta.judge import PROMPT_VERSION, judge, model_name
from delta.retrieve import Passage

from .scifact import SHA

LABELS = {"SUPPORT": "supported", "CONTRADICT": "contradicted"}


def select(archive, per_label=6):
    """Take the first eligible examples in stable hash order, without consulting predictions."""
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA:
        raise ValueError("Expected the SciFact archive specified in bench.scifact.")
    with tarfile.open(archive, mode="r:gz") as data:
        claims = [
            json.loads(line) for line in data.extractfile("data/claims_dev.jsonl")
        ]
        docs = {
            str(d["doc_id"]): d["abstract"]
            for d in map(json.loads, data.extractfile("data/corpus.jsonl"))
        }
    remaining = dict.fromkeys(LABELS, per_label)
    for item in sorted(
        claims, key=lambda c: hashlib.sha256(str(c["id"]).encode()).digest()
    ):
        if len(item["evidence"]) != 1:
            continue
        doc, sets = next(iter(item["evidence"].items()))
        if len(sets) != 1 or len(sets[0]["sentences"]) != 1:
            continue
        label = sets[0]["label"]
        if not remaining[label]:
            continue
        remaining[label] -= 1
        pos = sets[0]["sentences"][0]
        yield item["id"], item["claim"], doc, pos, docs[doc][pos], LABELS[label]
        if not any(remaining.values()):
            return
    raise ValueError("Not enough matching claims.")


def run(archive, engine):
    rows = []
    for cid, claim, doc, pos, source, gold in select(archive):
        answer = judge(claim, [Passage("E1", doc, 1, source)], engine)
        row = {
            "claim_id": cid,
            "doc_id": doc,
            "sentence_index": pos,
            "gold": gold,
            "raw_verdict": answer.get("raw", answer)["verdict"],
            "verdict": answer["verdict"],
            "guard": answer["guard"],
            "invalid": answer.get("invalid", False),
        }
        rows.append(row)
        print(cid, row["verdict"], flush=True)
    return {
        "split": "SciFact dev, one supplied gold rationale per claim",
        "archive_sha256": SHA,
        "model": model_name(engine),
        "prompt": PROMPT_VERSION,
        "correct": sum(r["verdict"] == r["gold"] for r in rows),
        "raw_correct": sum(r["raw_verdict"] == r["gold"] for r in rows),
        "count": len(rows),
        "predictions": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--engine", choices=["gguf", "ollama"], default="gguf")
    args = parser.parse_args()
    result = run(args.archive, args.engine)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["correct"], "/", result["count"])

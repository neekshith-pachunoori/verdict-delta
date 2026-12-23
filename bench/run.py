"""Run with python -m bench.run [--engine gguf|ollama|baseline] [--out path.json]."""

import argparse
import json
from pathlib import Path

from delta.judge import NEI, audit, model_name

from .cases import CASES, corpus


def evaluate(engine, method="fusion", k=5):
    search = corpus()
    cases = []
    for family, a, b in CASES:
        result = audit(search, [a[0], b[0]], engine, method, k)
        for answer, (_, gold, cite) in zip(result["answers"], (a, b)):
            answer.update(gold=gold, gold_id=cite)
        cases.append({"edit": family, **result})
        print(
            f"{family}: " + " / ".join(x["verdict"] for x in result["answers"]),
            flush=True,
        )
    return {"model": model_name(engine), "metrics": score(cases), "cases": cases}


def score(cases):
    answers = [a for c in cases for a in c["answers"]]
    cited = [a for a in answers if a["verdict"] != NEI]
    found = [
        any(e["id"] == a["gold_id"] for e in c["evidence"])
        for c in cases
        for a in c["answers"]
        if a["gold_id"]
    ]

    def correct(a):
        return not a.get("invalid") and a["gold"] == a["verdict"]

    return {
        "claims": len(answers),
        "correct": sum(map(correct, answers)),
        "pairs": len(cases),
        "both_correct": sum(all(map(correct, c["answers"])) for c in cases),
        "raw_correct": sum(
            a.get("raw", a.get("before_rule", a))["verdict"] == a["gold"]
            and not a.get("invalid")
            for a in answers
        ),
        "evidence_hits": sum(found),
        "evidence_required": len(found),
        "decisive": len(cited),
        "correct_citations": sum(a["gold_id"] == a["evidence_id"] for a in cited),
        "unsupported_acceptances": sum(
            a["verdict"] == "supported" and a["gold"] != "supported" for a in answers
        ),
        "guarded": sum(a["guard"] for a in answers),
        "invalid": sum(bool(a.get("invalid")) for a in answers),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--engine", choices=["gguf", "ollama", "baseline"], default="baseline"
    )
    parser.add_argument(
        "--method", choices=["bm25", "char", "fusion"], default="fusion"
    )
    parser.add_argument("--k", type=int, choices=range(1, 9), default=5)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = evaluate(args.engine, args.method, args.k)
    print(report["metrics"])
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

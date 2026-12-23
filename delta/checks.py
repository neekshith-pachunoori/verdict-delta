"""Auditable post-processing. Never treat a missing number as direct refutation."""

import re

from .judge import NEI, REFUTE, SUPPORT, clean

# Only align explicit, single-valued point estimates; never rewrite sample size,
# dates, input conditions, ranges or approximations into competing measurements.
METRIC = re.compile(
    r"(?P<head>.+?\b(?:score of|accuracy of|precision of|recall of|latency of|error of|"
    r"(?:increased|reduced|decreased|improved|fell|rose) [^.;]{1,80}? by) )"
    r"(?P<value>\d+(?:\.\d+)?)(?P<unit>%| ms| seconds?| km)?(?P<tail>(?: compared (?:with|to) .+)?$)"
)


def reconcile(answer, rows):
    if answer.get("invalid"):
        return answer
    claim = clean(answer["claim"])
    literal = [p for p in rows if clean(p.text) == claim]
    target = METRIC.fullmatch(claim)
    different = []
    if target:
        for row in rows:
            match = METRIC.fullmatch(clean(row.text))
            if (
                match
                and all(target[key] == match[key] for key in ("head", "unit", "tail"))
                and float(target["value"]) != float(match["value"])
            ):
                different.append(row)
    if literal and different:
        result = (NEI, "NONE", "Conflicting point estimates in the retrieved passages.")
    elif literal:
        result = (
            SUPPORT,
            literal[0].id,
            "The claim matches the source sentence after normalization.",
        )
    elif different:
        result = (
            REFUTE,
            different[0].id,
            "The same wording and units give a different point estimate.",
        )
    else:
        return answer
    verdict, ref, reason = result
    return {
        **answer,
        "verdict": verdict,
        "evidence_id": ref,
        "reason": reason,
        "rule": True,
        "before_rule": {k: answer[k] for k in ("verdict", "evidence_id", "reason")},
    }


def checked(report):
    from .retrieve import Passage

    rows = [Passage(**p) for p in report["evidence"]]
    answers = [reconcile(a, rows) for a in report["answers"]]
    return {
        **report,
        "answers": answers,
        "checks": True,
        "changed": answers[0]["verdict"] != answers[1]["verdict"]
        if len(answers) == 2
        else None,
    }

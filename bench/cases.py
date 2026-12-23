"""Authored behavioral probes, never training examples. IDs depend on fixed file order."""

from pathlib import Path

from delta.retrieve import Search, index, read_file

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def corpus():
    docs = [
        (f.name, read_file(f.name, f.read_bytes()))
        for f in [EXAMPLES / (n + ".txt") for n in ("storm", "audio", "search")]
    ]
    return Search(index(docs))


# (edit family, (sentence, label, gold evidence), (edited sentence, label, gold evidence))
S, C, I = "supported", "contradicted", "insufficient"
CASES = [
    (
        "horizon",
        (
            "At 24 hours, Coral reduced mean track error by 12% compared with Drift.",
            S,
            "E3",
        ),
        (
            "At 72 hours, Coral reduced mean track error by 12% compared with Drift.",
            C,
            "E4",
        ),
    ),
    (
        "number",
        ("Freezing the encoder reduced training time by 30%.", S, "E14"),
        ("Freezing the encoder reduced training time by 13%.", C, "E14"),
    ),
    (
        "negation",
        ("Storms from the Atlantic were included in evaluation.", C, "E9"),
        ("Storms from the Atlantic were excluded from evaluation.", S, "E9"),
    ),
    (
        "causation",
        ("Image quality was associated with track error.", S, "E8"),
        ("Image quality caused track error.", I, None),
    ),
    (
        "scope",
        ("On the news subset, adding a reranker improved recall.", C, "E24"),
        ("On the legal subset, adding a reranker improved recall.", S, "E23"),
    ),
    (
        "condition",
        ("On noisy audio, the detector achieved an F1 score of 0.91.", C, "E16"),
        ("On clean audio, the detector achieved an F1 score of 0.91.", S, "E15"),
    ),
    (
        "missing dataset",
        ("On the medical subset, adding a reranker improved recall.", I, None),
        ("On the medical subset, adding a reranker reduced recall.", I, None),
    ),
    (
        "paraphrase",
        ("The detector processed mono speech at 16 kHz.", S, "E12"),
        ("The detector used single-channel speech sampled at 16 kHz.", S, "E12"),
    ),
    (
        "direction",
        ("The reranker increased median latency from 40 ms to 65 ms.", S, "E22"),
        ("The reranker decreased median latency from 65 ms to 40 ms.", C, "E22"),
    ),
    (
        "unreported",
        ("The detector achieved 80% accuracy on unseen microphones.", I, None),
        ("The detector achieved 90% accuracy on unseen microphones.", I, None),
    ),
    (
        "unit",
        (
            "The reranker increased median latency from 40 seconds to 65 seconds.",
            C,
            "E22",
        ),
        (
            "The reranker increased median latency from 40 milliseconds to 65 milliseconds.",
            S,
            "E22",
        ),
    ),
    (
        "missing period",
        (
            "At 96 hours, Coral increased mean track error by 6% compared with Drift.",
            I,
            None,
        ),
        (
            "At 72 hours, Coral increased mean track error by 6% compared with Drift.",
            S,
            "E4",
        ),
    ),
    (
        "negation control",
        ("The study did not report GPU memory usage.", S, "E27"),
        ("The study omitted GPU memory usage.", S, "E27"),
    ),
    (
        "population",
        ("The evaluation included 18 held-out storms from the Atlantic.", C, "E9"),
        (
            "The evaluation included 18 held-out storms from the North Indian Ocean.",
            S,
            "E2",
        ),
    ),
    (
        "unknown",
        ("The evaluation contained 800 questions in Spanish.", I, None),
        ("The evaluation contained 800 questions in French.", I, None),
    ),
]

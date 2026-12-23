# Research trail

The design question was how to expose a scientific claim that sounds plausible after a small edit. This is an engineering synthesis of 14 papers based on abstracts and method descriptions. No reproduction of their training runs or claims of research novelty is implied.

| Paper | Idea used or decision informed |
|---|---|
| [FEVER](https://aclanthology.org/N18-1074/) · Thorne et al., 2018 | Three outcomes separate contradictions from missing evidence. |
| [Fact or Fiction: Verifying Scientific Claims](https://aclanthology.org/2020.emnlp-main.609/) · Wadden et al., 2020 | Separate source selection, rationale and label. Use SciFact dev for real abstract retrieval. |
| [Evaluating Models’ Local Decision Boundaries via Contrast Sets](https://aclanthology.org/2020.findings-emnlp.117/) · Gardner et al., 2020 | Test a nearby edit of each statement and count a pair only if both answers are correct. |
| [Beyond Accuracy: Behavioral Testing of NLP Models with CheckList](https://aclanthology.org/2020.acl-main.442/) · Ribeiro et al., 2020 | Include edits that should preserve the label as controls against blindly flipping. |
| [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) · Lewis et al., 2020 | Choose a small set of external evidence before generation. This implementation uses inference-time retrieval. |
| [Dense Passage Retrieval](https://arxiv.org/abs/2004.04906) · Karpukhin et al., 2020 | Motivates testing semantic retrieval on paraphrases. A learned dense index is deferred pending measured gains over the inexpensive lexical baseline. |
| [Reciprocal Rank Fusion](https://doi.org/10.1145/1571941.1572114) · Cormack et al., 2009 | Merge ranked lists without assuming scores from separate queries or methods share a scale. Use 1/(60+rank). |
| [Lost in the Middle](https://arxiv.org/abs/2307.03172) · Liu et al., 2023 | Give both calls the same short, ordered evidence list. A long context window alone does not guarantee that relevant passages are used. |
| [FActScore](https://arxiv.org/abs/2305.14251) · Min et al., 2023 | Request one atomic assertion at a time. Automatic decomposition is outside the scope of this experiment. |
| [Enabling Large Language Models to Generate Text with Citations](https://arxiv.org/abs/2305.14627) · Gao et al., 2023 | Check citation identity separately from label quality and render quotes directly from the source. |
| [RAGAs](https://arxiv.org/abs/2309.15217) · Es et al., 2023 | Evaluate retrieval and generation separately. Here both use known labels rather than an LLM grader. |
| [Chain-of-Verification](https://arxiv.org/abs/2309.11495) · Dhuliawala et al., 2023 | Independent calls isolate the two judgments. Only the independence principle is borrowed. |
| [Self-RAG](https://arxiv.org/abs/2310.11511) · Asai et al., 2023 | Keep a review step after generation. The checks here use deterministic rules and do not train reflection tokens. |
| [Sources of Hallucination by Large Language Models on Inference Tasks](https://arxiv.org/abs/2305.14552) · McKenna et al., 2023 | A familiar assertion may still lack support. Add unreported outcomes and absent conditions to the probes. |

## Design boundaries

- Retrieval receives both claims. Each verifier sees only its own claim plus the common evidence. The **other wording may indirectly affect retrieval**. Use a single-claim run to examine this effect.
- Preserve the exact extracted span, file label and physical page. A sentence ID proves provenance only. A perfectly valid reference can still be irrelevant.
- The signal of interest is correctness under edits. A verdict change by itself is neither success nor failure. The expected labels are authored independently of model inference and never enter the prompt.
- Measuring the two model sizes with one prompt does not isolate the effect of model scale rigorously. Both use Q4_K_M quantization and greedy decoding. The prompt includes an example of contradiction, which may bias a very small model. A balanced few-shot study would test that hypothesis.

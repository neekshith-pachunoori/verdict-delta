# Evaluation and error analysis

## 1. Can retrieval find the paper?

We downloaded the [SciFact](https://github.com/allenai/scifact) archive, indexed each title and abstract as one document and evaluated the 188 development claims with at least one annotated evidence document. The 112 remaining claims have no gold evidence set for this metric. No labels are passed into retrieval.

| Method | Hit@1 | Hit@5 | Hit@10 | MRR@10 |
|---|---:|---:|---:|---:|
| BM25 | 136/188 | 165/188 | 177/188 | 0.79280 |
| Character trigram cosine | 85/188 | 135/188 | 146/188 | 0.56524 |
| Reciprocal rank fusion | 109/188 | 159/188 | 170/188 | 0.68898 |

Hit@k asks if any annotated document appears among the first k of 5,183. MRR@10 averages the reciprocal of the first correct rank and gives zero for a miss. Fusion uses each method’s first 30 hits with constant 60. BM25 won on all four metrics here. These are document retrieval results on a subset of dev, with no LLM involved. They do not measure sentence retrieval within a PDF or verification accuracy.

Reproduce with `python -m bench.scifact --out runs/scifact.json`. The runner verifies the archive digest, reads two JSONL members in memory and writes aggregate counts. Supply `--archive path/to/data.tar.gz` to reuse an existing download. [Recorded results](scifact.json).

## 2. Does the verifier notice a small change?

[15 hand-authored pairs](../bench/cases.py) cover 30 assertions on three fictional studies. There are 14 supported, 8 contradicted and 8 insufficient claims. The 28 evidence units are identical across all tests. Each pair gets its own shared top five. Both claims are sent in separate calls, with no gold labels, other claim or previous answer. In the fusion runs every required gold sentence was retrievable within the first three. This small diagnostic is intentionally easy on retrieval.

| Setup | Correct labels / 30 | Both correct / 15 |
|---|---:|---:|
| Exact sentence baseline | 18 | 4 |
| Baseline plus point-estimate rules | 20 | 6 |
| Qwen2.5 0.5B, validated | 8 | 0 |
| Qwen2.5 0.5B, validated + rules | 18 | 7 |
| Qwen2.5 1.5B, validated | 18 | 6 |
| Qwen2.5 1.5B, validated + rules | 21 | 9 |

These rows use fusion. Validation checks output format, passage IDs and numeric presence in a support citation. The optional rules compare normalized sentences and narrow point-estimate templates. They were added after a pilot failure, so this is a development set. The step from the stronger rule baseline to the checked model is only one additional correct claim, but three more completely correct pairs. A larger independent test is needed before interpreting these differences as general gains.

The checked 1.5B fusion run matched the annotated passage on 21 of 29 decisive outputs. This is a strict citation hit count across all decisive predictions, including claims with no gold citation. A matching ID cannot establish entailment. The tiny model predicted contradiction throughout the raw run. The 1.5B model failed all eight insufficient cases after checks. An absent condition still often triggers a false contradiction.

### Where the 1.5B fusion run went wrong

Rows show the hand-assigned label. Columns show what the verifier returned after checks. All eight examples with missing evidence were misclassified as contradictions.

| Reference / prediction | Supported | Contradicted | Insufficient |
|---|---:|---:|---:|
| Supported | 14 | 0 | 0 |
| Contradicted | 0 | 7 | 1 |
| Insufficient | 0 | 8 | 0 |

### Inspect a failure

At 24 hours the fictional storm study reports a 12% reduction. At 72 hours it reports a 6% increase. In the recorded fusion run, the model initially supported the edited 72-hour claim using the 24-hour passage. The number check rejected that support. It returned insufficient even though a different passage contradicted the claim. Rejecting an invalid citation does not automatically identify the correct one.

### Reproduce

Python 3.12 on Linux CPU, llama-cpp-python 0.3.38, Q4_K_M ChatML weights, temperature 0, seed 7, 4,096-token window, maximum 240 generated tokens. Threading and different backends can change results. No model weights or third-party datasets are committed.

| Checkpoint | SHA-256 |
|---|---|
| [Qwen2.5 0.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |
| [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |

Run `python -m bench.compare` for the recorded traces and deterministic checks. A fresh run uses `python -m bench.run --engine gguf --method fusion --out runs/my-report.json` after configuring the model. See [setup instructions](../README.md). To inspect rule changes on your own run, pass your report path to `python -m bench.compare runs/my-report.json`.

## 3. Change the retriever, keep the model fixed

The separate [BM25 trace](../bench/qwen-bm25.json) used the same 1.5B model, 30 claims, shared five passages per pair, prompt and seed. It scored 17/30 and 5/15 pairs after basic validation, then 21/30 and 9/15 pairs with the same optional checks. The latter score ties fusion, but the errors differ. For instance, the causal claim about image quality was accepted with BM25 and contradicted with fusion. The source reports an association only, so neither verdict is justified. Both methods retrieved the relevant passage. This is why the UI shows evidence and reference labels alongside aggregate performance.

## 4. Can the model judge a claim when the relevant sentence is supplied?

We ran Qwen2.5 1.5B Instruct (Q4_K_M) on 12 existing SciFact dev claims. The model received the annotated evidence sentence and the original claim. It could return any of the three labels. The experiment isolates the judgment step by supplying the correct evidence directly. There was no retrieval, rewriting, fine-tuning or point-estimate override in this run.

| Reference label | Correct | Tested |
|---|---:|---:|
| Supported | 3 | 6 |
| Contradicted | 5 | 6 |
| Overall | 8 | 12 |

The raw model got 9/12 right. The validation step changed one correct prediction to insufficient, giving **66.7% accuracy (8/12)**. **Contradiction recall was 83.3% (5/6)**, while support recall was 50% (3/6). Each class contains only six cases, so a single error changes its recall by 16.7 percentage points. Always choosing a single one of the two reference classes scores 6/12. The small, balanced sample omits insufficient-evidence claims and cannot estimate end-to-end performance on the full dataset.

**Sampling.** Keep only development claims with one evidence document, one rationale set and one sentence in that set. Sort by the SHA-256 digest of the decimal claim ID and take the first six examples per class. This selection rule was fixed before inference. The model never receives the gold label. The [saved predictions](pilot.json) identify every claim, document and zero-based sentence index without republishing abstract text.

**Reproduction.** Set `DELTA_GGUF` to the 1.5B checkpoint above, then run the following from the repository root. The script verifies the archive digest before reading it.

```bash
curl -fL https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz -o data.tar.gz
python -m bench.pilot --archive data.tar.gz --out runs/pilot.json
```

# VerdictDelta · Stress-testing scientific claims one edit at a time

**Would an LLM catch a result attributed to the wrong dataset?** You change one detail in a claim. VerdictDelta holds the retrieved evidence fixed and asks a local language model to judge each version independently. Every decisive answer links back to the exact passage and page.

![Recorded Qwen2.5 1.5B comparison. The claim that reranking improved recall is contradicted for news and supported for legal text.](docs/verdict-delta.svg)

[Run the app](#run-locally) · [Results and errors](docs/evaluation.md) · [14 research papers](docs/research.md) · [Model prompts](delta/judge.py)

## Try the experiment in 30 seconds

Download the repository ZIP under **Code**, extract it, and open [docs/demo.html](docs/demo.html) in a browser. The offline viewer replays **45 recorded comparisons** across three model and retrieval configurations. No API key or installation is required.

1. Start with **Scope**. Passages E23 and E24 explain why changing one word changes the answer.
2. Try **Paraphrase**. Different wording should preserve the verdict.
3. Switch to **Missing dataset**. The paper never mentions a medical subset. The model calls the claim contradicted when it should say insufficient evidence.

The demonstration uses hand-written cases about three fictional studies so individual changes can be tested in isolation. For a live audit, upload a text PDF or paste your own source into the local app.

## Measured results

The numbers below come from actual executions of this repository. The linked files preserve model predictions, benchmark counts and the information needed to reproduce each experiment.

| Question | Measured outcome | Run record |
|---|---|---|
| Can BM25 find a relevant paper among 5,183 abstracts? | **165/188 (87.8%)** SciFact dev claims with annotated evidence had a gold paper in the top five. | [Retrieval counts](docs/scifact.json) |
| Can Qwen judge a published claim given its annotated sentence? | Qwen2.5 1.5B achieved **66.7% accuracy (8/12)** and **83.3% contradiction recall (5/6)** after validation on a small, balanced SciFact pilot. | [Supplied-evidence pilot](docs/pilot.json) |
| How often does Qwen get both versions of a claim right? | **9/15 pairs** with Qwen2.5 1.5B and checks, versus **4/15** with exact matching and **6/15** with rules alone. | [Recorded predictions](bench/qwen.json) · [Baseline](bench/baseline.json) |
| Does the model recognize missing information? | **0/8** insufficient-evidence cases were classified correctly in that checked fusion run. | [Error analysis](docs/evaluation.md) |

Retrieval and the supplied-evidence pilot test different stages. The separate paired experiment measured **21/30 correct labels** on a small development suite. Correct retrieval still left room for incorrect judgments, especially when the requested condition was absent.

## What happens behind the UI

```mermaid
flowchart LR
    D[PDF or text] --> I[Page-aware index]
    A[Original claim] --> R[Rank both queries]
    B[Edited claim] --> R
    I --> R
    R --> E[Shared top five]
    E --> X[Independent call A]
    E --> Y[Independent call B]
    A --> X
    B --> Y
    X --> C[Check IDs and numbers]
    Y --> C
    C --> Z[Compare verdicts and export evidence]
```

1. **Controlled retrieval.** Extract sentence-sized passages and preserve physical pages. BM25 is the live default. Character trigram cosine is a spelling-sensitive alternative. Reciprocal rank fusion combines results across the two claims and optionally across retrievers.
2. **Independent LLM judgments.** Each call sees one claim and the same ordered evidence pool. The response schema permits **supported**, **contradicted** or **insufficient** and restricts citations to retrieved passage IDs. No model sees the other response or the benchmark labels.
3. **Source checks.** The app displays the actual extracted text. A missing citation or unsupported numeric value in a support claim triggers abstention. Optional rules handle exact sentences and conflicting point estimates with matching wording and units. Expand the trace to inspect the model's original output.
4. **Behavioral evaluation.** Measure both answers together. A system that changes its label on every edit fails paraphrase controls.

## Run locally

Use Python 3.12. On Windows, double-click `start.cmd` in the extracted directory. It creates a virtual environment, installs dependencies and starts the app. For manual setup in PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

On Linux or macOS run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

Visit http://127.0.0.1:8000. Use **New audit** to upload a paper, paste text or load the sample. Select **Exact sentence baseline** to try live retrieval without a model. Interactive API documentation is at `/docs`.

### Live LLM options

**Ollama.** Install [Ollama](https://ollama.com/download), start the local service and run `ollama pull qwen2.5:7b`. Choose Ollama in the UI. Override the tag with the environment variable `DELTA_MODEL` before launching the app. The adapter uses the [structured output API](https://docs.ollama.com/capabilities/structured-outputs) at 127.0.0.1:11434. Only use locally installed models for private papers. The recorded runs used the GGUF backend below.

**GGUF.** To reproduce the recorded 1.5B runs, download [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) separately. Point the app at its actual location. In PowerShell, after creating the environment, run

```powershell
.\.venv\Scripts\python.exe -m pip install llama-cpp-python==0.3.38 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary=llama-cpp-python
$env:DELTA_GGUF = "$HOME\Downloads\qwen2.5-1.5b-instruct-q4_k_m.gguf"
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

If no compatible CPU wheel is available, use Ollama or follow [llama-cpp-python's installation instructions](https://github.com/abetlen/llama-cpp-python). The adapter expects Qwen2.5 Instruct with ChatML. Model files are ignored by Git.

## Reproduce the tests

Use the virtual environment’s Python. The first four commands need no model or network. The last two require a dataset download or a configured local model.

```bash
python -m unittest discover -v
python -m bench.run --engine baseline
python -m bench.compare
python -m bench.demo
python -m bench.scifact --out runs/scifact.json
python -m bench.run --engine gguf --method bm25 --out runs/my-report.json
```

The tests check pair-order invariance, citation restrictions, malformed JSON, conflicting numbers, page handling, uploaded documents, separate model calls and recorded metrics. The CI workflow needs no credentials or model weights.

## Practical limits

Use trusted, text-based documents on localhost. The API accepts up to five files of at most 8 MB each, at most 80 pages per PDF and 600,000 extracted characters overall. No OCR or chart understanding is provided. Sentence segmentation can break on abbreviations or tables. Numbers are compared as text without unit conversions. One passage must justify a decisive verdict, so multi-hop evidence may be missed. Source text can influence the model despite prompt precautions. Inspect every citation and explanation before relying on it.

The server keeps no application database. Uploaded data can be temporarily spooled by the web framework. Exported reports include source excerpts and file names. Do not publish private reports.

## Code map

- [Retrieval](delta/retrieve.py) · [Prompts and adapters](delta/judge.py) · [Checks](delta/checks.py)
- [FastAPI](delta/api.py) · [Frontend](web/) · [Test suite](tests/)
- [Controlled test pairs](bench/cases.py) · [SciFact evaluation](bench/scifact.py) · [Model traces](bench/)

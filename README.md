# VerdictDelta

VerdictDelta checks whether a research paper supports a claim. Give it a PDF and a sentence, then change one detail in the sentence. A local language model checks both versions against the same passages and shows which page it used for each decision.

For example, one of the demo studies reports that reranking improved recall for legal documents and reduced it for news articles. Qwen picked up on that difference. When asked about medical documents, though, it said the claim was false. The study never mentioned medical documents.

That last case is why the app shows the source text alongside each verdict. You can see for yourself whether the paper contradicts the claim or simply leaves the question open.

## Try the demo

[Download the project ZIP](https://github.com/neekshith-pachunoori/verdict-delta/archive/refs/heads/main.zip), extract it, and open `docs/demo.html` in a browser. Choose **Scope** and **Missing dataset** to see the examples above.

The demo works offline and replays 45 recorded comparisons across three configurations. To [check your own paper](#run-locally), you’ll need Python 3.12 and a local model.

## How it works

Changing one word can change which paragraph a search returns. That makes it hard to tell whether the model reacted to the edit or just read a different part of the paper.

VerdictDelta [searches for both claims](delta/retrieve.py) and combines the rankings into a shared list of up to five passages. It uses BM25 by default. You can also try character trigrams or combine both methods with reciprocal rank fusion.

The app sends [two independent requests](delta/judge.py) to the model. Each includes one claim and the same passages in the same order. The model chooses *supported*, *contradicted*, or *insufficient evidence*.

If the model cites a passage that doesn’t contain a number it claims to have verified, the app marks the evidence as insufficient. You can inspect the original response and see whether any [additional checks](delta/checks.py) changed the verdict.

## Results

I tested [15 pairs of claims](bench/cases.py) written for three fictional studies. Some edits change the meaning. Others just rephrase the original claim. A pair counts as correct only when the system gets both versions right.

| Method | Correct pairs |
|---|---:|
| Exact sentence matching | 4/15 |
| Exact matching with numeric checks | 6/15 |
| Qwen2.5 1.5B with citation and number validation | 6/15 |
| Qwen2.5 1.5B with all checks enabled | 9/15 |

With rank fusion and all checks enabled, Qwen got **21 of 30 individual claims right**. Eight of the nine mistakes came from the same problem as the medical documents example. The model treated missing evidence as a contradiction.

I also ran two separate tests on [SciFact](https://github.com/allenai/scifact).

- **Retrieval.** BM25 searched 5,183 abstracts and found an annotated paper in the top five for [165 of 188 claims](docs/scifact.json) (87.8%).
- **Verification.** In a [small pilot](docs/pilot.json), Qwen received the annotated sentence directly. After validation, it achieved **66.7% accuracy (8/12)** and **83.3% contradiction recall (5/6)**. With only six examples per class, one mistake makes a big difference.

The [evaluation notes](docs/evaluation.md) explain the scoring and walk through a failed prediction. The [research notes](docs/research.md) cover the papers that informed the design.

## Run locally

From the project folder, follow the steps for your operating system. On Windows, you can double-click `start.cmd` instead of running the PowerShell commands.

### Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

### Linux or macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

Open [localhost:8000](http://127.0.0.1:8000) and select **New audit**. You can try **Exact sentence baseline** without installing a model. The [API docs](http://127.0.0.1:8000/docs) are available while the server is running.

### Local models

To use [Ollama](https://ollama.com/download), start the service, run `ollama pull qwen2.5:7b`, and select Ollama in the app. Set `DELTA_MODEL` before starting the server if you want to use a different model.

The recorded 1.5B runs used [Qwen2.5 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) with llama.cpp. To reproduce them on Windows, download the model, stop the server with Ctrl+C, and run the following in PowerShell. Adjust the path if you saved the file elsewhere.

```powershell
.\.venv\Scripts\python.exe -m pip install llama-cpp-python==0.3.38 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary=llama-cpp-python
$env:DELTA_GGUF = "$HOME\Downloads\qwen2.5-1.5b-instruct-q4_k_m.gguf"
.\.venv\Scripts\python.exe -m uvicorn delta.api:app --host 127.0.0.1 --port 8000
```

The GGUF adapter expects Qwen2.5 Instruct with ChatML. If a compatible CPU wheel is unavailable, see the [llama-cpp-python installation guide](https://github.com/abetlen/llama-cpp-python).

## Reproduce the results

Use the virtual environment’s Python. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if the environment isn’t active.

These commands run the tests, evaluate the baseline, compare the saved runs, and rebuild the offline demo.

```bash
python -m unittest discover -v
python -m bench.run --engine baseline
python -m bench.compare
python -m bench.demo
```

To download SciFact and rerun the retrieval benchmark, use the first command below. The second runs the paired tests with your configured GGUF model and rank fusion.

```bash
python -m bench.scifact --out runs/scifact.json
python -m bench.run --engine gguf --method fusion --out runs/my-report.json
```

For the 12-claim SciFact experiment, follow the [pilot instructions](docs/evaluation.md#4-can-the-model-judge-a-claim-when-the-relevant-sentence-is-supplied).

## Limitations

Use PDFs with selectable text. The app can’t read scanned pages or charts, and tables can break into fragments. Each verdict relies on one passage, so check the surrounding paragraphs for qualifications. The number check doesn’t convert units.

You can upload up to five files of 8 MB each, with a limit of 80 pages per PDF and 600,000 extracted characters in total. For private papers, keep the server on localhost and use a locally installed model. The web framework may temporarily store uploads, and exported reports contain filenames and excerpts.
